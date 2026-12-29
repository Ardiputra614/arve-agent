//! `POST /v1/read`: ambil satu alamat web dan kembalikan isinya sebagai Markdown ringkas, per bagian.
//!
//! Tanpa browser: JavaScript di halaman tidak dijalankan, dan itu dikatakan apa adanya. Penolakan situs
//! (401, 403, 429, captcha) dilaporkan, tidak diakali. Alamat internal ditolak tepat sebelum tersambung, pada
//! alamat IP yang benar-benar dipakai, jadi pengalihan (redirect) dan DNS yang berubah-ubah ikut terjaga.

use crate::page::{self, Page, Wall};
use serde_json::{json, Value};
use std::io::Read;
use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};
use ureq::unversioned::resolver::{DefaultResolver, ResolvedSocketAddrs, Resolver};
use ureq::unversioned::transport::{DefaultConnector, NextTimeout};
use url::Url;

const MAX_HTML: usize = 3 * 1024 * 1024;
const MAX_TEXT: usize = 4 * 1024 * 1024; // hasil yang disimpan per halaman
const MAX_REDIRECTS: usize = 5;
const MAX_READERS: usize = 4;
const TIMEOUT: Duration = Duration::from_secs(25);
const PART: usize = 8000; // huruf per bagian, kira-kira 2 ribu token
const KEEP: Duration = Duration::from_secs(600);
const KEEP_PAGES: usize = 8;

/// (status HTTP jawaban, kode, pesan, status dari situs)
#[derive(Debug)]
pub struct Problem {
    pub status: u16,
    pub code: &'static str,
    pub message: String,
    pub site_status: u16,
}

fn problem(status: u16, code: &'static str, message: impl Into<String>) -> Problem {
    Problem { status, code, message: message.into(), site_status: 0 }
}

// ---------------------------------------------------------------- alamat internal

fn public_v4(ip: Ipv4Addr) -> bool {
    let [a, b, c, _] = ip.octets();
    !(matches!(a, 0 | 10 | 127 | 224..=255)
        || (a == 100 && (64..128).contains(&b)) // CGNAT, Tailscale
        || (a == 169 && b == 254) // termasuk metadata cloud
        || (a == 172 && (16..32).contains(&b))
        || (a == 192 && (b == 168 || (b == 0 && (c == 0 || c == 2)) || (b == 88 && c == 99)))
        || (a == 198 && (matches!(b, 18 | 19) || (b == 51 && c == 100)))
        || (a == 203 && b == 0 && c == 113))
}

fn public_v6(ip: Ipv6Addr) -> bool {
    if let Some(v4) = ip.to_ipv4_mapped() {
        return public_v4(v4);
    }
    let s = ip.segments();
    if s[..6] == [0x64, 0xff9b, 0, 0, 0, 0] {
        return public_v4(Ipv4Addr::from((u32::from(s[6]) << 16) | u32::from(s[7]))); // NAT64
    }
    // hanya 2000::/3, tanpa blok khusus (Teredo dan sejenisnya, dokumentasi, 6to4)
    (0x2000..0x4000).contains(&s[0])
        && !(s[0] == 0x2001 && (s[1] < 0x200 || s[1] == 0xdb8))
        && s[0] != 0x2002
        && !(s[0] == 0x3fff && s[1] < 0x1000)
}

pub fn public(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(v4) => public_v4(v4),
        IpAddr::V6(v6) => public_v6(v6),
    }
}

/// Mencari alamat IP lalu menolak yang internal. ureq tersambung persis ke alamat yang dikembalikan di sini.
#[derive(Debug)]
struct Guard {
    private_ok: bool,
}

impl Resolver for Guard {
    fn resolve(&self, uri: &ureq::http::Uri, config: &ureq::config::Config, timeout: NextTimeout) -> Result<ResolvedSocketAddrs, ureq::Error> {
        let found = DefaultResolver::default().resolve(uri, config, timeout)?;
        match found.iter().find(|a| !self.private_ok && !public(a.ip())) {
            Some(bad) => {
                let why = format!("alamat internal diblokir ({} → {})", uri.host().unwrap_or(""), bad.ip());
                Err(std::io::Error::new(std::io::ErrorKind::PermissionDenied, why).into())
            }
            None => Ok(found),
        }
    }
}

// ---------------------------------------------------------------- mengambil halaman

struct Fetched {
    url: Url,
    kind: String,
    body: Vec<u8>,
    cut: bool,
}

fn parse_url(text: &str) -> Result<Url, Problem> {
    let url = Url::parse(text.trim()).map_err(|_| problem(400, "url", "URL tidak valid"))?;
    if !matches!(url.scheme(), "http" | "https") || url.host_str().is_none_or(str::is_empty) {
        return Err(problem(400, "url", "URL harus diawali http:// atau https://"));
    }
    if !url.username().is_empty() || url.password().is_some() {
        return Err(problem(400, "url", "URL tidak boleh berisi nama pengguna atau sandi"));
    }
    Ok(url)
}

fn network(e: ureq::Error) -> Problem {
    match e {
        ureq::Error::Timeout(_) => problem(504, "timeout", format!("situs belum menjawab dalam {} detik", TIMEOUT.as_secs())),
        ureq::Error::HostNotFound => problem(502, "network", "nama situs tidak ditemukan"),
        ureq::Error::Io(e) if e.kind() == std::io::ErrorKind::PermissionDenied => problem(403, "private", e.to_string()),
        e => problem(502, "network", format!("tidak bisa membuka situs: {}", crate::short(&e.to_string()))),
    }
}

fn refusal(status: u16) -> Problem {
    let why = match status {
        401 | 402 => "halaman ini perlu login atau berlangganan",
        403 | 451 => "situs menolak dibaca otomatis",
        404 | 410 => "halaman tidak ada",
        429 => "situs meminta jeda, coba lagi nanti",
        500.. => "situsnya sedang bermasalah",
        _ => "situs tidak memberikan halamannya",
    };
    Problem { site_status: status, ..problem(502, "http", format!("HTTP {status}: {why}")) }
}

fn fetch(url: Url, private_ok: bool) -> Result<Fetched, Problem> {
    let until = Instant::now() + TIMEOUT;
    let config = ureq::Agent::config_builder()
        .http_status_as_error(false)
        .max_redirects(0) // diikuti sendiri di bawah, supaya tiap alamat baru diperiksa
        .max_redirects_will_error(false)
        .proxy(None) // lewat proxy, alamat IP tujuan tidak bisa diperiksa
        .tls_config(ureq::tls::TlsConfig::builder().root_certs(ureq::tls::RootCerts::PlatformVerifier).build())
        .user_agent(format!("Mozilla/5.0 (compatible; arve-agent-reader/{})", crate::VERSION))
        .build();
    let agent = ureq::Agent::with_parts(config, DefaultConnector::default(), Guard { private_ok });
    let mut url = url;
    for _ in 0..=MAX_REDIRECTS {
        let left = until.saturating_duration_since(Instant::now()).max(Duration::from_millis(1));
        let request = agent.get(url.as_str()).config().timeout_global(Some(left)).build();
        let res = request
            .header("Accept", "text/html,application/xhtml+xml,application/json;q=0.9,text/*;q=0.8,*/*;q=0.5")
            .header("Accept-Language", "id,en;q=0.8")
            .call()
            .map_err(network)?;
        let status = res.status().as_u16();
        let header = |n: &str| res.headers().get(n).map(|v| String::from_utf8_lossy(v.as_bytes()).into_owned());
        if let (301 | 302 | 303 | 307 | 308, Some(to)) = (status, header("location")) {
            url = parse_url(url.join(&to).map_err(|_| problem(502, "network", "situs mengalihkan ke alamat yang tidak valid"))?.as_str())?;
            continue;
        }
        if header("cf-mitigated").is_some_and(|v| v.contains("challenge")) {
            return Err(human());
        }
        if !(200..300).contains(&status) {
            return Err(refusal(status));
        }
        let kind = header("content-type").unwrap_or_default().to_lowercase();
        let mut body = Vec::new();
        res.into_body().into_reader().take(MAX_HTML as u64 + 1).read_to_end(&mut body).map_err(|e| {
            if e.kind() == std::io::ErrorKind::TimedOut || Instant::now() >= until {
                problem(504, "timeout", format!("situs belum selesai mengirim halaman dalam {} detik", TIMEOUT.as_secs()))
            } else {
                problem(502, "network", format!("halaman terputus: {}", crate::short(&e.to_string())))
            }
        })?;
        let cut = body.len() > MAX_HTML;
        body.truncate(MAX_HTML);
        return Ok(Fetched { url, kind, body, cut });
    }
    Err(problem(502, "network", "situs terlalu banyak mengalihkan alamat"))
}

fn human() -> Problem {
    problem(502, "human", "situs meminta verifikasi manusia (captcha), jadi halaman ini tidak dibaca")
}

/// Pengodean huruf: BOM, header, <meta charset>, lalu UTF-8 (atau Windows-1252 bila bukan UTF-8).
fn decode(body: &[u8], kind: &str) -> String {
    let label = |text: &str| -> Option<&'static encoding_rs::Encoding> {
        let rest = &text[text.find("charset=")? + 8..];
        let name = rest.trim_start_matches(['"', '\'', ' ']).split(['"', '\'', ' ', ';', '>', '/']).next()?;
        encoding_rs::Encoding::for_label(name.as_bytes())
    };
    let head = String::from_utf8_lossy(&body[..body.len().min(2048)]).to_lowercase();
    // error_len None: hanya terpotong di tengah huruf, tetap UTF-8
    let utf8 = std::str::from_utf8(body).map_or_else(|e| e.error_len().is_none(), |_| true);
    let guess = if utf8 { encoding_rs::UTF_8 } else { encoding_rs::WINDOWS_1252 };
    let encoding = label(kind).or_else(|| label(&head)).unwrap_or(guess);
    encoding.decode(body).0.into_owned()
}

fn to_page(got: &Fetched, everything: bool) -> Result<Page, Problem> {
    let kind = got.kind.split(';').next().unwrap_or("").trim();
    let start = got.body.iter().position(|b| !b.is_ascii_whitespace()).map_or(&[][..], |i| &got.body[i..]);
    let looks_html = start.first() == Some(&b'<') && !start.starts_with(b"<?xml");
    if kind == "text/html" || kind == "application/xhtml+xml" || (kind.is_empty() && looks_html) {
        let mut page = page::extract(&decode(&got.body, &got.kind), &got.url, everything);
        page.cut |= got.cut;
        let mut size = 0;
        let fits = page.blocks.iter().take_while(|b| (size += b.len(), size <= MAX_TEXT).1).count();
        if fits < page.blocks.len() && fits > 0 {
            page.blocks.truncate(fits);
            page.cut = true;
        }
        return Ok(page);
    }
    let texty = kind.starts_with("text/") || kind.ends_with("json") || kind.ends_with("xml") || kind.ends_with("yaml") || kind.ends_with("javascript");
    if !(texty || (kind.is_empty() && !got.body.contains(&0))) {
        return Err(problem(415, "type", format!("bukan halaman teks ({}), jadi tidak bisa dibaca di sini", crate::short(kind))));
    }
    let text = decode(&got.body, &got.kind);
    Ok(Page { blocks: vec![text.trim().to_string()], cut: got.cut, ..Page::default() })
}

// ---------------------------------------------------------------- endpoint

struct Kept {
    asked: String,
    everything: bool,
    at: Instant,
    url: String,
    page: Page,
}

#[derive(Default)]
pub struct Reader {
    active: AtomicUsize,
    kept: Mutex<Vec<Kept>>, // supaya bagian 2, 3, … tidak mengambil halamannya lagi
}

struct Slot<'a>(&'a AtomicUsize);
impl Drop for Slot<'_> {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

fn answer(kept: &Kept, part: usize, limit: usize) -> Result<Value, Problem> {
    let page = &kept.page;
    if page.wall == Wall::Human {
        return Err(human());
    }
    let parts = page::split(&page.blocks, limit);
    let Some(text) = parts.get(part - 1) else {
        return Err(problem(400, "part", format!("halaman ini hanya {} bagian", parts.len())));
    };
    let mut out = json!({
        "url": kept.url, "title": page.title, "part": part, "parts": parts.len(),
        "needs_js": page.wall == Wall::JavaScript, "text": text,
    });
    if page.wall == Wall::JavaScript {
        out["description"] = json!(page.description);
    }
    if page.cut {
        out["cut"] = json!(true); // halaman lebih besar dari batas; sisanya tidak dibaca
    }
    Ok(out)
}

impl Reader {
    pub fn read(&self, request: &Value, private_ok: bool) -> Result<Value, Problem> {
        let asked = request["url"].as_str().ok_or_else(|| problem(400, "url", "isi \"url\" dengan alamat halaman"))?;
        let number = |k: &str, default: usize| request[k].as_u64().map_or(default, |n| n.min(1_000_000) as usize);
        let part = number("part", 1).max(1);
        let limit = number("max_chars", PART).clamp(500, 100_000);
        let everything = request["full"] == true;
        let url = parse_url(asked)?;
        if part > 1 {
            let mut kept = self.kept.lock().unwrap_or_else(|e| e.into_inner());
            kept.retain(|k| k.at.elapsed() < KEEP);
            if let Some(k) = kept.iter().find(|k| k.asked == url.as_str() && k.everything == everything) {
                return answer(k, part, limit);
            }
        }
        let busy = self.active.fetch_add(1, Ordering::SeqCst) >= MAX_READERS;
        let _slot = Slot(&self.active);
        if busy {
            return Err(problem(503, "busy", "pembaca web sedang penuh, coba lagi sebentar"));
        }
        let asked = url.to_string();
        let got = fetch(url, private_ok)?;
        let page = to_page(&got, everything)?;
        let fresh = Kept { asked, everything, at: Instant::now(), url: got.url.to_string(), page };
        let out = answer(&fresh, part, limit);
        let mut kept = self.kept.lock().unwrap_or_else(|e| e.into_inner());
        kept.retain(|k| k.at.elapsed() < KEEP && !(k.asked == fresh.asked && k.everything == everything));
        if kept.len() >= KEEP_PAGES {
            kept.remove(0);
        }
        kept.push(fresh);
        out
    }
}
