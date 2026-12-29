//! arve-router: titik masuk kompatibel OpenAI di 127.0.0.1 untuk combo ARVE Agent.
//!
//! Membaca `~/.arve/combos.json` dan `~/.arve/.env` yang sama dengan agent, di setiap permintaan, jadi tidak
//! ada setelan kedua. Satu permintaan dijawab satu model: yang pertama di combo, dan bila kena limit, galat,
//! atau terlalu lambat, key berikutnya lalu model berikutnya. Hanya memakai API key; kuota langganan
//! (mis. login ChatGPT) sengaja tidak dilayani di sini.
//!
//! `POST /v1/read` membaca halaman web untuk agent (read.rs, page.rs).

mod page;
mod read;

use serde_json::{json, Value};
use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc::{sync_channel, Receiver, RecvTimeoutError};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const VERSION: &str = env!("CARGO_PKG_VERSION");
const MAX_BODY: usize = 32 * 1024 * 1024;
const MAX_CONNECTIONS: usize = 12; // 8 chat + 4 pembaca web
const MAX_KEYS: usize = 5;

/// (nama, base URL, variabel key, model bawaan). Harus sama dengan PROVIDERS di arve_agent.py
/// (diperiksa tests/test_router.py). `custom` memakai ARVE_BASE_URL dan ARVE_MODEL.
const PROVIDERS: &[(&str, &str, &str, &str)] = &[
    ("openai", "https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-4o-mini"),
    ("openrouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "anthropic/claude-sonnet-4.5"),
    ("anthropic", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", "claude-sonnet-4-5"),
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-2.5-flash"),
    ("groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY", "llama-3.3-70b-versatile"),
    ("deepseek", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "deepseek-chat"),
    ("opencode", "https://opencode.ai/inference/openai/v1", "OPENCODE_API_KEY", "deepseek-v4-pro"),
    ("ollama", "http://localhost:11434/v1", "", "qwen2.5-coder:7b"),
    ("custom", "", "ARVE_API_KEY", ""),
];

type Env = HashMap<String, String>;

fn parse_env(text: &str) -> Env {
    let mut out = Env::new();
    for line in text.lines() {
        let line = line.trim();
        if line.starts_with('#') {
            continue;
        }
        if let Some((k, v)) = line.split_once('=') {
            let k = k.trim();
            let k = k.strip_prefix("export ").unwrap_or(k).trim();
            let v = v.trim().trim_matches(|c| c == '"' || c == '\'');
            if !k.is_empty() {
                out.insert(k.to_string(), v.to_string());
            }
        }
    }
    out
}

/// Lingkungan proses ditimpa isi .env, supaya key yang baru diisi langsung terpakai.
fn load_env(dir: &Path) -> Env {
    let mut env: Env = std::env::vars().collect();
    if let Ok(text) = std::fs::read_to_string(dir.join(".env")) {
        env.extend(parse_env(&text));
    }
    env.remove(GEMINI_TOKEN);
    if let Some((token, project)) = gemini_login(dir) {
        env.insert(GEMINI_TOKEN.into(), token);
        env.insert(GEMINI_PROJECT.into(), project);
    }
    env
}

const GEMINI_TOKEN: &str = "_GEMINI_TOKEN";
const GEMINI_PROJECT: &str = "_GEMINI_PROJECT";

/// Login Google milik agent (gemini.json). Router hanya memakai access token yang masih berlaku;
/// memperbaruinya tugas agent, sebelum mengirim permintaan ke sini.
fn gemini_login(dir: &Path) -> Option<(String, String)> {
    let v: Value = serde_json::from_str(&std::fs::read_to_string(dir.join("gemini.json")).ok()?).ok()?;
    let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).ok()?.as_secs();
    if v["expires_at"].as_u64()? <= now + 30 {
        return None;
    }
    Some((v["access_token"].as_str()?.into(), v["project_id"].as_str()?.into()))
}

fn load_combos(dir: &Path) -> Vec<(String, Vec<String>)> {
    let data = std::fs::read_to_string(dir.join("combos.json")).ok();
    let data: Option<Value> = data.and_then(|t| serde_json::from_str(&t).ok());
    let Some(Value::Object(map)) = data else { return Vec::new() };
    map.into_iter()
        .filter_map(|(name, members)| {
            let members: Vec<String> = members.as_array()?.iter().filter_map(|m| m.as_str().map(String::from)).collect();
            (!members.is_empty()).then_some((name, members))
        })
        .collect()
}

#[derive(Clone, Debug)]
struct Target {
    provider: String,
    base: String,
    model: String,
    keys: Vec<String>,
    project: Option<String>, // login Google: header x-goog-user-project
}

/// "penyedia:model" → alamat, model, dan semua key penyedia itu (KEY, KEY_2, … KEY_5).
fn resolve(entry: &str, env: &Env) -> Result<Target, String> {
    let (provider, model) = entry.trim().split_once(':').unwrap_or((entry.trim(), ""));
    let provider = provider.trim().to_lowercase();
    if provider == "chatgpt" {
        return Err("login ChatGPT hanya dipakai oleh agent, tidak lewat router".into());
    }
    #[cfg(test)]
    if provider == "test" {
        // tes: "test:<base url>" sebagai penyedia kedua
        return Ok(Target { provider, base: model.to_string(), model: "m".into(), keys: vec!["d".into()], project: None });
    }
    let Some(&(_, base, key_env, default)) = PROVIDERS.iter().find(|p| p.0 == provider) else {
        return Err(format!("penyedia '{provider}' tidak dikenal"));
    };
    let get = |k: &str| env.get(k).map(|v| v.trim().to_string()).filter(|v| !v.is_empty());
    let (mut base, mut default) = (base.to_string(), default.to_string());
    if provider == "custom" {
        base = get("ARVE_BASE_URL").ok_or("ARVE_BASE_URL belum diisi")?.trim_end_matches('/').to_string();
        default = get("ARVE_MODEL").unwrap_or_default();
    }
    let mut keys = Vec::new();
    let mut project = None;
    if !key_env.is_empty() {
        keys.extend(get(key_env));
        for n in 2..=MAX_KEYS {
            keys.extend(get(&format!("{key_env}_{n}")));
        }
        if keys.is_empty() && provider == "gemini" {
            keys.extend(get(GEMINI_TOKEN));
            project = get(GEMINI_PROJECT);
        }
        if keys.is_empty() && provider != "custom" {
            return Err(format!("{key_env} belum diisi"));
        }
    }
    let model = if model.trim().is_empty() { default } else { model.trim().to_string() };
    if model.is_empty() {
        return Err("nama model belum ditulis".into());
    }
    if keys.is_empty() {
        keys.push(String::new()); // penyedia tanpa key (ollama, URL sendiri)
    }
    Ok(Target { provider, base, model, keys, project })
}

fn needs_cache_marks(provider: &str, model: &str) -> bool {
    let m = model.to_lowercase();
    (m.contains("claude") && (provider == "openrouter" || provider == "anthropic"))
        || (m.contains("gemini") && provider == "openrouter")
}

/// Badan permintaan untuk satu penyedia: nama model diganti, penanda cache dibuang bila tidak dikenal.
fn body_for(req: &Value, t: &Target) -> Value {
    let mut body = req.clone();
    body["model"] = json!(t.model);
    let marks = needs_cache_marks(&t.provider, &t.model);
    if !(t.provider == "openrouter" && t.model.to_lowercase().contains("claude")) {
        if let Some(o) = body.as_object_mut() {
            o.remove("cache_control");
        }
    }
    if !marks {
        if let Some(messages) = body.get_mut("messages").and_then(Value::as_array_mut) {
            for message in messages {
                let Some(parts) = message.get("content").and_then(Value::as_array) else { continue };
                if !parts.iter().any(|p| p.get("cache_control").is_some()) {
                    continue;
                }
                let only_text = parts.iter().all(|p| p["type"] == "text");
                let text: String = parts.iter().filter_map(|p| p["text"].as_str()).collect();
                if only_text {
                    message["content"] = json!(text);
                } else if let Some(parts) = message["content"].as_array_mut() {
                    for p in parts {
                        if let Some(o) = p.as_object_mut() {
                            o.remove("cache_control");
                        }
                    }
                }
            }
        }
    }
    body
}

// ---------------------------------------------------------------- istirahat (cooldown)

/// (entri, urutan key) → sampai kapan dicoba paling akhir, dan berapa kali berturut-turut kena limit.
type Cooling = Mutex<HashMap<(String, usize), Rest>>;

#[derive(Clone, Copy)]
struct Rest {
    until: Instant,
    strikes: u32,
}

struct State {
    dir: PathBuf,
    cooling: Cooling,
    active: AtomicUsize,
    reader: read::Reader,
}

fn rest_for(status: u16, retry_after: Option<u64>, strikes: u32) -> u64 {
    match status {
        // tanpa petunjuk penyedia: 15, 30, 60, 120, 240, lalu 300 detik; kembali ke awal setelah berhasil
        429 => retry_after.unwrap_or_else(|| (15u64 << strikes.min(5)).min(300)).clamp(5, 3600),
        401..=403 => 600,
        400 | 404 | 413 | 422 => 0, // soal permintaannya (mis. konteks kepanjangan), bukan penyedianya
        _ => 120,
    }
}

/// Pesan yang berarti kena limit atau saldo habis, apa pun status HTTP-nya (mis. Groq memakai 413).
const LIMIT_WORDS: &[&str] = &[
    "rate limit",
    "rate_limit",
    "too many requests",
    "tokens per minute",
    "requests per minute",
    "quota exceeded",
    "exceeded your current quota",
    "insufficient credit",
    "credit balance is too low",
    "overloaded",
];

fn classify(status: u16, message: &str) -> u16 {
    let message = message.to_lowercase();
    if !matches!(status, 401..=403) && LIMIT_WORDS.iter().any(|w| message.contains(w)) {
        429
    } else {
        status
    }
}

/// Galat yang mungkin sembuh dengan key lain milik penyedia yang sama.
fn key_problem(status: u16) -> bool {
    matches!(status, 401 | 402 | 403 | 429)
}

// ---------------------------------------------------------------- panggilan ke penyedia

struct Failure {
    status: u16, // 0 = tidak ada jawaban HTTP (putus, lambat)
    retry_after: Option<u64>,
    reason: String,
}

fn failure(status: u16, reason: impl Into<String>) -> Failure {
    Failure { status, retry_after: None, reason: reason.into() }
}

enum Answer {
    Full(Vec<u8>),
    Stream(Vec<u8>, Receiver<std::io::Result<Vec<u8>>>),
}

struct Reply {
    content_type: String,
    answer: Answer,
}

#[derive(Clone, Copy)]
struct Limits {
    slow: Duration,  // batas sampai jawaban mulai datang, bila masih ada cadangan
    total: Duration, // batas menunggu untuk cadangan terakhir
}

fn http() -> ureq::Agent {
    ureq::Agent::config_builder()
        .http_status_as_error(false)
        .max_redirects(0) // key tidak boleh ikut ke alamat lain
        .max_redirects_will_error(false)
        .accept_encoding(ureq::config::AutoHeaderValue::None) // jawaban mengalir tidak boleh tertahan kompresi
        // sertifikat diperiksa dengan daftar CA milik sistem, seperti agent (Python)
        .tls_config(ureq::tls::TlsConfig::builder().root_certs(ureq::tls::RootCerts::PlatformVerifier).build())
        .timeout_connect(Some(Duration::from_secs(20)))
        .build()
        .into()
}

fn short(text: &str) -> String {
    let text: String = text.split_whitespace().collect::<Vec<_>>().join(" ");
    text.chars().take(160).collect()
}

fn error_text(body: &str) -> String {
    let v: Value = serde_json::from_str(body).unwrap_or(Value::Null);
    let msg = v["error"]["message"].as_str().or(v["error"].as_str()).or(v["message"].as_str());
    short(msg.unwrap_or(body))
}

/// None selagi belum ada baris `data:` yang utuh (komentar "sedang diproses" bukan jawaban).
fn first_data(buf: &[u8]) -> Option<String> {
    let end = buf.iter().rposition(|&b| b == b'\n')?;
    String::from_utf8_lossy(&buf[..end])
        .lines()
        .find_map(|l| l.trim().strip_prefix("data:").map(|d| d.trim().to_string()))
}

fn attempt(t: &Target, key: &str, body: &Value, wait: Duration) -> Result<Reply, Failure> {
    let start = Instant::now();
    let stream = body["stream"] == true;
    let url = format!("{}/chat/completions", t.base);
    let mut req = http()
        .post(&url)
        .config()
        .timeout_recv_response(Some(wait))
        .timeout_recv_body(Some(Duration::from_secs(900)))
        .build()
        .header("Content-Type", "application/json")
        .header("User-Agent", &format!("arve-router/{VERSION}"));
    if !key.is_empty() {
        req = req.header("Authorization", &format!("Bearer {key}"));
    }
    if let Some(project) = &t.project {
        req = req.header("x-goog-user-project", project);
    }
    let bytes = serde_json::to_vec(body).map_err(|e| failure(0, e.to_string()))?;
    let res = req.send(&bytes[..]).map_err(|e| match e {
        ureq::Error::Timeout(_) => failure(0, format!("lambat: belum menjawab dalam {} detik", wait.as_secs())),
        e => failure(0, short(&format!("tidak bisa konek: {e}"))),
    })?;
    let status = res.status().as_u16();
    let header = |n: &str| res.headers().get(n).and_then(|v| v.to_str().ok()).map(String::from);
    let content_type = header("content-type").unwrap_or_else(|| "application/json".into());
    let retry_after = header("retry-after").and_then(|v| v.trim().parse().ok());
    let mut reader = res.into_body().into_reader();
    if !(200..300).contains(&status) {
        let mut text = Vec::new();
        let _ = reader.take(4096).read_to_end(&mut text);
        let reason = format!("HTTP {status}: {}", error_text(&String::from_utf8_lossy(&text)));
        return Err(Failure { status: classify(status, &reason), retry_after, reason });
    }
    if !content_type.contains("event-stream") {
        let mut full = Vec::new();
        reader.read_to_end(&mut full).map_err(|e| failure(0, short(&format!("jawaban terputus: {e}"))))?;
        let v: Value = serde_json::from_slice(&full).unwrap_or(Value::Null);
        let sse = full.starts_with(b"data:") || full.starts_with(b":");
        if !sse && v["choices"].as_array().is_none_or(|c| c.is_empty()) {
            return Err(failure(0, format!("jawaban tanpa isi: {}", error_text(&String::from_utf8_lossy(&full)))));
        }
        return Ok(Reply { content_type, answer: Answer::Full(full) });
    }
    // Aliran: baca di thread lain supaya bisa menyerah bila terlalu lama tidak ada isi.
    let (tx, rx) = sync_channel(32);
    std::thread::spawn(move || {
        let mut chunk = [0u8; 16 * 1024];
        loop {
            let item = match reader.read(&mut chunk) {
                Ok(0) => break,
                Ok(n) => Ok(chunk[..n].to_vec()),
                Err(e) => Err(e),
            };
            let stop = item.is_err();
            if tx.send(item).is_err() || stop {
                break;
            }
        }
    });
    let mut head = Vec::new();
    loop {
        let left = if stream { wait.saturating_sub(start.elapsed()) } else { wait };
        match rx.recv_timeout(left) {
            Ok(Ok(c)) => head.extend_from_slice(&c),
            Ok(Err(e)) => return Err(failure(0, short(&format!("jawaban terputus: {e}")))),
            Err(RecvTimeoutError::Timeout) => {
                return Err(failure(0, format!("lambat: belum ada isi dalam {} detik", wait.as_secs())))
            }
            Err(RecvTimeoutError::Disconnected) => return Err(failure(0, "aliran berakhir tanpa isi")),
        }
        if let Some(data) = first_data(&head) {
            let v: Value = serde_json::from_str(&data).unwrap_or(Value::Null);
            if !v["error"].is_null() && v["choices"].is_null() {
                let reason = format!("galat: {}", error_text(&data));
                return Err(failure(classify(0, &reason), reason));
            }
            if data == "[DONE]" {
                return Err(failure(0, "jawaban kosong"));
            }
            break;
        }
    }
    Ok(Reply { content_type, answer: Answer::Stream(head, rx) })
}

/// Penyedia yang tidak kenal stream/stream_options dicoba sekali lagi tanpa itu.
fn attempt_compat(t: &Target, key: &str, body: &Value, wait: Duration, total: Duration) -> Result<Reply, Failure> {
    let first = attempt(t, key, body, wait);
    match first {
        Err(f) if body["stream"] == true && matches!(f.status, 400 | 404 | 405 | 415 | 422 | 501) => {
            let mut plain = body.clone();
            plain["stream"] = json!(false);
            if let Some(o) = plain.as_object_mut() {
                o.remove("stream_options");
            }
            attempt(t, key, &plain, total).map_err(|_| f)
        }
        other => other,
    }
}

struct Success {
    reply: Reply,
    entry: String,
    note: String,
}

fn route(state: &State, env: &Env, entries: &[String], request: &Value, limits: Limits) -> Result<Success, String> {
    let now = Instant::now();
    let mut errors: Vec<(String, String)> = Vec::new();
    // (entri, target, urutan key); yang sedang istirahat dipindah ke belakang, urutan lain tetap
    let mut queue: Vec<(String, Target, usize)> = Vec::new();
    for entry in entries {
        match resolve(entry, env) {
            Ok(t) => (0..t.keys.len()).for_each(|i| queue.push((entry.clone(), t.clone(), i))),
            Err(e) => errors.push((entry.clone(), e)),
        }
    }
    {
        let cooling = state.cooling.lock().unwrap_or_else(|e| e.into_inner());
        queue.sort_by_key(|(e, _, i)| cooling.get(&(e.clone(), *i)).is_some_and(|r| r.until > now));
    }
    let mut skip: Vec<String> = Vec::new(); // entri yang galatnya bukan soal key
    for (n, (entry, target, key_index)) in queue.iter().enumerate() {
        if skip.contains(entry) {
            continue;
        }
        let has_backup = queue[n + 1..].iter().any(|(e, _, _)| !skip.contains(e));
        let stream = request["stream"] == true;
        let wait = if has_backup && stream { limits.slow } else { limits.total };
        let body = body_for(request, target);
        match attempt_compat(target, &target.keys[*key_index], &body, wait, limits.total) {
            Ok(reply) => {
                state.cooling.lock().unwrap_or_else(|e| e.into_inner()).remove(&(entry.clone(), *key_index));
                let first = &entries[0];
                let note = if entry != first {
                    let why = errors.iter().find(|(e, _)| e == first).map(|(_, r)| format!("gagal: {r}"));
                    format!("dijawab {entry}, karena {first} {}", why.unwrap_or_else(|| "baru saja gagal".into()))
                } else {
                    String::new()
                };
                return Ok(Success { reply, entry: entry.clone(), note });
            }
            Err(f) => {
                {
                    let mut cooling = state.cooling.lock().unwrap_or_else(|e| e.into_inner());
                    let slot = (entry.clone(), *key_index);
                    let strikes = cooling.get(&slot).map_or(0, |r| r.strikes);
                    let rest = rest_for(f.status, f.retry_after, strikes);
                    if rest > 0 {
                        let strikes = if f.status == 429 { strikes + 1 } else { strikes };
                        cooling.insert(slot, Rest { until: Instant::now() + Duration::from_secs(rest), strikes });
                    }
                }
                let label = if target.keys.len() > 1 { format!("{entry} (key {})", key_index + 1) } else { entry.clone() };
                eprintln!("arve-router: {label} gagal: {}", f.reason);
                if !key_problem(f.status) {
                    skip.push(entry.clone());
                }
                match errors.iter_mut().find(|(e, _)| e == entry) {
                    Some(old) => old.1 = f.reason,
                    None => errors.push((entry.clone(), f.reason)),
                }
            }
        }
    }
    Err(errors.iter().map(|(e, why)| format!("- {e}: {why}")).collect::<Vec<_>>().join("\n"))
}

// ---------------------------------------------------------------- server HTTP

struct Request {
    method: String,
    path: String,
    auth: String,
    external: bool, // diteruskan panel dari aplikasi luar: hanya combo, hanya API key
    body: Vec<u8>,
}

fn read_request(stream: &TcpStream) -> Result<Request, u16> {
    let mut r = BufReader::new(stream).take(64 * 1024);
    let mut line = String::new();
    r.read_line(&mut line).map_err(|_| 400u16)?;
    let mut parts = line.split_whitespace();
    let (method, path) = (parts.next().ok_or(400u16)?.to_string(), parts.next().ok_or(400u16)?.to_string());
    let (mut auth, mut length, mut external) = (String::new(), 0usize, false);
    loop {
        let mut h = String::new();
        if r.read_line(&mut h).map_err(|_| 400u16)? == 0 {
            return Err(400);
        }
        let h = h.trim_end();
        if h.is_empty() {
            break;
        }
        if let Some((k, v)) = h.split_once(':') {
            match k.to_ascii_lowercase().as_str() {
                "authorization" => auth = v.trim().to_string(),
                "x-arve-external" => external = true,
                "content-length" => length = v.trim().parse().map_err(|_| 400u16)?,
                _ => {}
            }
        }
    }
    if length > MAX_BODY {
        return Err(413);
    }
    r.set_limit(length as u64);
    let mut body = Vec::new();
    r.read_to_end(&mut body).map_err(|_| 400u16)?;
    if body.len() != length {
        return Err(400);
    }
    Ok(Request { method, path, auth, external, body })
}

fn header_safe(text: &str) -> String {
    short(text).chars().map(|c| if c.is_ascii() && !c.is_ascii_control() { c } else { '?' }).collect()
}

fn send_json(mut s: &TcpStream, status: u16, value: &Value) -> std::io::Result<()> {
    let body = value.to_string();
    let reason = match status {
        200 => "OK",
        400 => "Bad Request",
        401 => "Unauthorized",
        404 => "Not Found",
        403 => "Forbidden",
        413 => "Payload Too Large",
        415 => "Unsupported Media Type",
        424 => "Failed Dependency",
        502 => "Bad Gateway",
        503 => "Service Unavailable",
        504 => "Gateway Timeout",
        _ => "Error",
    };
    write!(
        s,
        "HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    )
}

fn error(s: &TcpStream, status: u16, message: &str) -> std::io::Result<()> {
    send_json(s, status, &json!({"error": {"message": message}}))
}

fn chunk(mut s: &TcpStream, data: &[u8]) -> std::io::Result<()> {
    if data.is_empty() {
        return Ok(());
    }
    write!(s, "{:x}\r\n", data.len())?;
    s.write_all(data)?;
    s.write_all(b"\r\n")?;
    s.flush()
}

fn send_reply(mut s: &TcpStream, ok: Success, idle: Duration) -> std::io::Result<()> {
    let mut head = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: {}\r\nTransfer-Encoding: chunked\r\nConnection: close\r\nX-Arve-Router-Model: {}\r\n",
        header_safe(&ok.reply.content_type),
        header_safe(&ok.entry)
    );
    if !ok.note.is_empty() {
        head.push_str(&format!("X-Arve-Router-Note: {}\r\n", header_safe(&ok.note)));
    }
    head.push_str("\r\n");
    s.write_all(head.as_bytes())?;
    match ok.reply.answer {
        Answer::Full(body) => chunk(s, &body)?,
        Answer::Stream(first, rest) => {
            chunk(s, &first)?;
            loop {
                match rest.recv_timeout(idle) {
                    Ok(Ok(data)) => chunk(s, &data)?,
                    Err(RecvTimeoutError::Disconnected) => break,
                    // putus di tengah: tanpa chunk penutup, supaya tidak dianggap jawaban utuh
                    Ok(Err(_)) | Err(RecvTimeoutError::Timeout) => return Ok(()),
                }
            }
        }
    }
    s.write_all(b"0\r\n\r\n")
}

fn same_secret(a: &str, b: &str) -> bool {
    a.len() == b.len() && a.bytes().zip(b.bytes()).fold(0u8, |d, (x, y)| d | (x ^ y)) == 0
}

fn seconds(env: &Env, key: &str, default: u64) -> Duration {
    Duration::from_secs(env.get(key).and_then(|v| v.trim().parse().ok()).filter(|&n| n > 0).unwrap_or(default))
}

fn handle(state: &State, key: &str, stream: &TcpStream) -> std::io::Result<()> {
    let req = match read_request(stream) {
        Ok(r) => r,
        Err(status) => return error(stream, status, "permintaan tidak valid"),
    };
    let path = req.path.split('?').next().unwrap_or("");
    if req.method == "GET" && path == "/health" {
        return send_json(stream, 200, &json!({"ok": true, "version": VERSION}));
    }
    if !same_secret(&req.auth, &format!("Bearer {key}")) {
        return error(stream, 401, "kunci router salah (ARVE_ROUTER_KEY)");
    }
    let mut env = load_env(&state.dir);
    if req.external {
        env.remove(GEMINI_TOKEN); // login Google hanya untuk agent sendiri
    }
    let combos = load_combos(&state.dir);
    match (req.method.as_str(), path) {
        ("GET", "/v1/models") => {
            let mut ids: Vec<String> = combos.iter().map(|(n, _)| n.clone()).collect();
            for m in combos.iter().flat_map(|(_, m)| m) {
                if !ids.contains(m) && resolve(m, &env).is_ok() {
                    ids.push(m.clone());
                }
            }
            let data: Vec<Value> = ids.iter().map(|id| json!({"id": id, "object": "model", "owned_by": "arve-router"})).collect();
            send_json(stream, 200, &json!({"object": "list", "data": data}))
        }
        ("POST", "/v1/chat/completions") => {
            let Ok(body) = serde_json::from_slice::<Value>(&req.body) else {
                return error(stream, 400, "badan permintaan bukan JSON");
            };
            let Some(model) = body["model"].as_str().map(str::to_string) else {
                return error(stream, 400, "isi \"model\" dengan nama combo atau penyedia:model");
            };
            let provider = model.split(':').next().unwrap_or("");
            let entries = match combos.iter().find(|(n, _)| *n == model) {
                Some((_, members)) => members.clone(),
                None if !req.external && PROVIDERS.iter().any(|p| p.0 == provider) => vec![model.clone()],
                None => return error(stream, 404, &format!("combo '{model}' tidak ada")),
            };
            let limits = Limits {
                slow: seconds(&env, "ARVE_ROUTER_SLOW", 45),
                total: seconds(&env, "ARVE_LLM_TIMEOUT", 180),
            };
            match route(state, &env, &entries, &body, limits) {
                Ok(ok) => send_reply(stream, ok, limits.total),
                Err(list) => error(stream, 424, &format!("Semua model di combo '{model}' gagal:\n{list}")),
            }
        }
        ("POST", "/v1/read") if !req.external => {
            let Ok(body) = serde_json::from_slice::<Value>(&req.body) else {
                return error(stream, 400, "badan permintaan bukan JSON");
            };
            let private_ok = env.get("ARVE_ALLOW_PRIVATE_FETCH").is_some_and(|v| v == "1");
            match state.reader.read(&body, private_ok) {
                Ok(page) => send_json(stream, 200, &page),
                Err(p) => {
                    let detail = json!({"message": p.message, "code": p.code, "status": p.site_status});
                    send_json(stream, p.status, &json!({"error": detail}))
                }
            }
        }
        _ => error(stream, 404, "alamat tidak ada"),
    }
}

fn serve(listener: TcpListener, state: Arc<State>, key: String) {
    for stream in listener.incoming().flatten() {
        let _ = stream.set_read_timeout(Some(Duration::from_secs(30)));
        let _ = stream.set_write_timeout(Some(Duration::from_secs(60)));
        if state.active.load(Ordering::SeqCst) >= MAX_CONNECTIONS {
            let _ = error(&stream, 503, "router sedang penuh");
            continue;
        }
        state.active.fetch_add(1, Ordering::SeqCst);
        let (state, key) = (state.clone(), key.clone());
        std::thread::spawn(move || {
            struct Done<'a>(&'a AtomicUsize);
            impl Drop for Done<'_> {
                fn drop(&mut self) {
                    self.0.fetch_sub(1, Ordering::SeqCst);
                }
            }
            let _done = Done(&state.active);
            let _ = handle(&state, &key, &stream);
        });
    }
}

/// Seperti protect_process() di agent: /proc/<pid>/environ (berisi API key) tidak bisa dibaca proses lain.
#[cfg(target_os = "linux")]
fn protect() {
    extern "C" {
        fn prctl(option: std::ffi::c_int, ...) -> std::ffi::c_int;
    }
    const PR_SET_DUMPABLE: std::ffi::c_int = 4;
    // SAFETY: PR_SET_DUMPABLE hanya menerima angka dan tidak menyentuh memori kita.
    unsafe { prctl(PR_SET_DUMPABLE, 0 as std::ffi::c_ulong) };
}
#[cfg(not(target_os = "linux"))]
fn protect() {}

fn main() {
    if std::env::args().any(|a| a == "--version" || a == "-V") {
        println!("arve-router {VERSION}");
        return;
    }
    protect();
    // ring, bukan aws-lc: build statis tetap sederhana (rustls menandai ring "usang" karena belum pasca-kuantum)
    #[allow(deprecated)]
    let _ = rustls::crypto::ring::default_provider().install_default();
    let dir = std::env::var_os("ARVE_ROUTER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(std::env::var_os("HOME").unwrap_or_default()).join(".arve"));
    let env = load_env(&dir);
    let key = env.get("ARVE_ROUTER_KEY").cloned().unwrap_or_default();
    if key.len() < 16 {
        eprintln!("arve-router: ARVE_ROUTER_KEY belum diisi (minimal 16 karakter)");
        std::process::exit(2);
    }
    let port: u16 = env.get("ARVE_ROUTER_PORT").and_then(|v| v.trim().parse().ok()).unwrap_or(20129);
    // hanya 127.0.0.1: tidak pernah dibuka ke jaringan
    let listener = match TcpListener::bind(("127.0.0.1", port)) {
        Ok(l) => l,
        Err(e) => {
            eprintln!("arve-router: port {port} tidak bisa dipakai: {e}");
            std::process::exit(1);
        }
    };
    eprintln!("arve-router {VERSION} di http://127.0.0.1:{port}/v1");
    let state = Arc::new(State { dir, cooling: Mutex::new(HashMap::new()), active: AtomicUsize::new(0), reader: read::Reader::default() });
    serve(listener, state, key);
}

#[cfg(test)]
mod tests;
#[cfg(test)]
mod read_tests;
