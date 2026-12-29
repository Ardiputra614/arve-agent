//! HTML → Markdown ringkas untuk AI: menu, iklan, skrip, dan bagian tersembunyi dibuang; judul, tautan, tabel,
//! kode, dan gambar yang punya keterangan disimpan.
//!
//! Pohonnya sengaja sederhana (bukan pohon HTML5 lengkap): kedalaman dan jumlah elemen dibatasi, dan semua
//! langkahnya linear, supaya halaman yang sengaja dirusak tidak menghabiskan CPU, memori, atau stack server.

use html5ever::tendril::StrTendril;
use html5ever::tokenizer::states::RawKind;
use html5ever::tokenizer::{BufferQueue, Tag, TagKind, Token, TokenSink, TokenSinkResult, Tokenizer};
use std::cell::{Cell, RefCell};
use std::collections::HashSet;
use url::Url;

const MAX_DEPTH: usize = 200;
const MAX_NODES: usize = 300_000;
const MAX_IMAGES: usize = 20;
const MAX_COLUMNS: usize = 30;

/// Atribut yang dipakai; sisanya tidak disimpan.
const ATTRS: &[&str] = &[
    "alt", "aria-hidden", "aria-label", "class", "colspan", "content", "data-src", "height", "hidden", "href", "id",
    "name", "property", "role", "src", "start", "style", "title", "width",
];
const VOID: &[&str] = &[
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr",
];
const BLOCK: &[&str] = &[
    "address", "article", "aside", "blockquote", "caption", "center", "dd", "details", "dialog", "dir", "div", "dl",
    "dt", "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup",
    "hr", "legend", "li", "main", "menu", "nav", "ol", "p", "pre", "search", "section", "summary", "table", "tbody",
    "td", "tfoot", "th", "thead", "tr", "ul",
];
/// Tidak pernah berisi teks untuk dibaca.
const DROP: &[&str] = &[
    "audio", "button", "canvas", "embed", "head", "iframe", "input", "link", "meta", "noembed", "noframes",
    "noscript", "object", "option", "script", "select", "style", "svg", "template", "textarea", "title", "video",
];
/// Kerangka situs, bukan isi halaman.
const CHROME_TAGS: &[&str] = &["dialog", "nav", "search"];
const CHROME_ROLES: &[&str] =
    &["alertdialog", "banner", "complementary", "contentinfo", "dialog", "menu", "menubar", "navigation", "search"];
const CHROME_NAMES: &[&str] = &[
    "ad", "ads", "advertisement", "adsbygoogle", "breadcrumb", "breadcrumbs", "comment-respond", "modal",
    "navbar", "navigation", "newsletter", "popup", "related-posts", "share", "sharedaddy", "sidebar", "site-footer",
    "site-header", "skip-link", "social", "toc-mobile",
];
const CHROME_PREFIXES: &[&str] =
    &["ad-", "ads-", "advert", "cookie", "share-", "social-", "sidebar-", "newsletter-", "gdpr", "consent"];

#[derive(Default)]
struct Node {
    tag: String, // kosong = teks
    attrs: Vec<(String, String)>,
    text: String,
    kids: Vec<usize>,
    blocky: bool,  // elemen blok, atau berisi elemen blok
    weight: usize, // jumlah huruf di luar tautan, tanpa bagian yang dibuang
    all: usize,    // sama, termasuk huruf di dalam tautan
    drop: bool,
}

impl Node {
    fn attr(&self, name: &str) -> Option<&str> {
        self.attrs.iter().find(|(k, _)| k == name).map(|(_, v)| v.trim())
    }
}

fn has(list: &[&str], tag: &str) -> bool {
    list.contains(&tag)
}

// ---------------------------------------------------------------- HTML → pohon

#[derive(Default)]
struct Tree {
    nodes: Vec<Node>,
    stack: Vec<usize>,
    title: String,
    script_bytes: usize,
    scripts: usize,
    full: bool, // batas elemen tercapai
}

impl Tree {
    fn top(&self) -> usize {
        *self.stack.last().unwrap_or(&0)
    }

    fn tag(&self, id: usize) -> &str {
        &self.nodes[id].tag
    }

    fn add(&mut self, node: Node) -> usize {
        let (id, parent) = (self.nodes.len(), self.top());
        self.nodes.push(node);
        self.nodes[parent].kids.push(id);
        id
    }

    /// Menutup elemen terbuka terdekat yang ada di `names`, kecuali terhalang elemen di `stop`.
    fn close(&mut self, names: &[&str], stop: impl Fn(&str) -> bool) {
        for i in (1..self.stack.len()).rev() {
            let tag = self.tag(self.stack[i]);
            if has(names, tag) {
                self.stack.truncate(i);
                return;
            }
            if stop(tag) {
                return;
            }
        }
    }

    fn text(&mut self, text: &str) {
        let top = self.top();
        match self.tag(top) {
            "script" => {
                self.script_bytes += text.len();
                return;
            }
            "style" => return,
            "title" => {
                let in_svg = self.stack.iter().any(|&i| self.tag(i) == "svg");
                if !in_svg && self.title.len() < 1000 {
                    self.title.push_str(text);
                }
                return;
            }
            _ => {}
        }
        if let Some(&last) = self.nodes[top].kids.last() {
            if self.tag(last).is_empty() {
                self.nodes[last].text.push_str(text);
                return;
            }
        }
        self.add(Node { text: text.into(), ..Node::default() });
    }

    fn start(&mut self, tag: &Tag) -> TokenSinkResult<()> {
        let name: &str = &tag.name;
        let raw = match name {
            "script" => Some(RawKind::ScriptData),
            "title" | "textarea" => Some(RawKind::Rcdata),
            "style" | "iframe" | "xmp" | "noembed" | "noframes" => Some(RawKind::Rawtext),
            _ => None,
        };
        if matches!(name, "html" | "head" | "body") {
            return TokenSinkResult::Continue;
        }
        if self.nodes.len() >= MAX_NODES {
            self.full = true;
            return TokenSinkResult::Continue;
        }
        let block = has(BLOCK, name);
        if block && !matches!(name, "tr" | "td" | "th" | "tbody" | "thead" | "tfoot" | "caption") {
            self.close(&["p"], |t| has(BLOCK, t));
        }
        match name {
            "li" => self.close(&["li"], |t| matches!(t, "ul" | "ol" | "menu" | "table")),
            "dt" | "dd" => self.close(&["dt", "dd"], |t| matches!(t, "dl" | "table")),
            "tr" => self.close(&["tr"], |t| t == "table"),
            "td" | "th" => self.close(&["td", "th"], |t| matches!(t, "tr" | "table")),
            "tbody" | "thead" | "tfoot" => self.close(&["tbody", "thead", "tfoot"], |t| t == "table"),
            "h1" | "h2" | "h3" | "h4" | "h5" | "h6" => {
                self.close(&["h1", "h2", "h3", "h4", "h5", "h6"], |t| has(BLOCK, t))
            }
            "a" => self.close(&["a"], |t| matches!(t, "td" | "th" | "table")),
            "script" => self.scripts += 1,
            _ => {}
        }
        let attrs = tag
            .attrs
            .iter()
            .filter(|a| has(ATTRS, &a.name.local))
            .map(|a| (a.name.local.to_string(), a.value.chars().take(2000).collect()))
            .collect();
        let foreign = tag.self_closing && self.stack.iter().any(|&i| matches!(self.tag(i), "svg" | "math"));
        let closed = tag.self_closing && matches!(name, "svg" | "math");
        let id = self.add(Node { tag: name.into(), attrs, blocky: block, ..Node::default() });
        // skrip dan sejenisnya selalu dibuka, supaya isinya tidak dikira teks halaman
        if !has(VOID, name) && !foreign && !closed && (self.stack.len() < MAX_DEPTH || raw.is_some()) {
            self.stack.push(id);
        }
        raw.map_or(TokenSinkResult::Continue, TokenSinkResult::RawData)
    }

    fn end(&mut self, name: &str) {
        let cell = matches!(name, "table" | "tr" | "td" | "th" | "tbody" | "thead" | "tfoot");
        if has(BLOCK, name) {
            self.close(&[name], |t| t == "table" || (!cell && matches!(t, "td" | "th")));
        } else {
            self.close(&[name], |t| has(BLOCK, t));
        }
    }
}

#[derive(Default)]
struct Sink {
    tree: RefCell<Tree>,
    cdata: Cell<bool>,
}

impl TokenSink for Sink {
    type Handle = ();

    fn process_token(&self, token: Token, _line: u64) -> TokenSinkResult<()> {
        let mut tree = self.tree.borrow_mut();
        let mut out = TokenSinkResult::Continue;
        match token {
            Token::TagToken(tag) if tag.kind == TagKind::StartTag => out = tree.start(&tag),
            Token::TagToken(tag) => tree.end(&tag.name),
            Token::CharacterTokens(text) => tree.text(&text),
            _ => {}
        }
        let top = tree.top();
        self.cdata.set(matches!(tree.tag(top), "svg" | "math"));
        out
    }

    fn adjusted_current_node_present_but_not_in_html_namespace(&self) -> bool {
        self.cdata.get()
    }
}

fn parse(html: &str) -> Tree {
    let sink = Sink::default();
    {
        let mut tree = sink.tree.borrow_mut();
        tree.nodes.push(Node { tag: "body".into(), blocky: true, ..Node::default() });
        tree.stack.push(0);
    }
    let input = BufferQueue::default();
    input.push_back(StrTendril::from(html));
    let tokenizer = Tokenizer::new(sink, Default::default());
    while !input.is_empty() {
        let _ = tokenizer.feed(&input);
    }
    tokenizer.end();
    tokenizer.sink.tree.take()
}

// ---------------------------------------------------------------- memilih isi

fn hidden(n: &Node) -> bool {
    if n.attr("hidden").is_some_and(|v| v != "until-found") || n.attr("aria-hidden") == Some("true") {
        return true;
    }
    let style: String = n.attr("style").unwrap_or("").to_lowercase().split_whitespace().collect();
    style.contains("display:none") || style.contains("visibility:hidden")
}

/// Bagian yang dibuang hanya karena namanya (class/id) menunjuk kerangka situs.
fn named_chrome(n: &Node) -> bool {
    [n.attr("class"), n.attr("id")].into_iter().flatten().flat_map(str::split_whitespace).any(|name| {
        let name = name.to_lowercase();
        // "menu" bisa juga daftar makanan: hanya dibuang bila hampir semuanya tautan
        (name == "menu" && n.weight < 60) || has(CHROME_NAMES, &name) || CHROME_PREFIXES.iter().any(|p| name.starts_with(p))
    })
}

struct Doc {
    nodes: Vec<Node>,
}

impl Doc {
    /// Menandai yang dibuang dan menghitung bobot. Anak selalu bernomor lebih besar daripada induknya, jadi
    /// cukup satu putaran maju (konteks) dan satu putaran mundur (jumlah), tanpa rekursi.
    fn measure(&mut self, everything: bool) {
        let n = self.nodes.len();
        let mut inside = vec![(false, false); n]; // (di dalam article/main, di dalam tautan)
        for id in 0..n {
            let node = &self.nodes[id];
            let (mut content, mut link) = inside[id];
            let tag = node.tag.as_str();
            let mut drop = has(DROP, tag) || (!tag.is_empty() && id > 0 && hidden(node));
            if !everything && !drop {
                drop = has(CHROME_TAGS, tag)
                    || (matches!(tag, "aside" | "header" | "footer") && !content) // di dalam artikel bisa berisi catatan
                    || node.attr("role").is_some_and(|r| has(CHROME_ROLES, r));
            }
            content |= matches!(tag, "article" | "main" | "blockquote") || node.attr("role") == Some("main");
            link |= tag == "a";
            for k in self.nodes[id].kids.clone() {
                inside[k] = (content, link);
            }
            let node = &mut self.nodes[id];
            node.drop = drop;
            node.all = letters(&node.text);
            node.weight = if link { 0 } else { node.all };
        }
        self.sum();
        if !everything {
            // nama class hanya petunjuk: jangan sampai membuang isi utamanya
            let limit = self.nodes[0].weight / 3;
            for node in &mut self.nodes[1..] {
                if !node.drop && !node.tag.is_empty() && node.weight <= limit && named_chrome(node) {
                    node.drop = true;
                }
            }
            self.sum();
        }
    }

    fn sum(&mut self) {
        for id in (0..self.nodes.len()).rev() {
            if self.nodes[id].tag.is_empty() {
                continue;
            }
            let (mut weight, mut all, mut blocky) = (0, 0, false);
            for &k in &self.nodes[id].kids {
                let kid = &self.nodes[k];
                if !kid.drop {
                    weight += kid.weight;
                    all += kid.all;
                    blocky |= kid.blocky;
                }
            }
            self.nodes[id].weight = weight;
            self.nodes[id].all = all;
            self.nodes[id].blocky |= blocky;
        }
    }

    /// Elemen terkecil yang masih memuat hampir semua teks halaman; <main> atau satu <article> diutamakan.
    fn main_node(&self) -> usize {
        let total = self.nodes[0].weight;
        let mut best = 0;
        let mut live = vec![false; self.nodes.len()];
        live[0] = true;
        for id in 0..self.nodes.len() {
            if !live[id] {
                continue;
            }
            let node = &self.nodes[id];
            for &k in &node.kids {
                live[k] = !self.nodes[k].drop;
            }
            let main = matches!(node.tag.as_str(), "main" | "article") || node.attr("role") == Some("main");
            if main && node.weight >= 200 && node.weight * 2 >= total && best == 0 {
                best = id;
            }
        }
        let enough = self.nodes[best].weight * 9 / 10;
        loop {
            let kids = &self.nodes[best].kids;
            let Some(&k) = kids.iter().find(|&&k| {
                let kid = &self.nodes[k];
                enough > 200 && !kid.drop && kid.weight >= enough && kid.blocky && !matches!(kid.tag.as_str(), "table" | "ul" | "ol" | "pre" | "blockquote" | "dl" | "p")
            }) else {
                break;
            };
            best = k;
        }
        best
    }
}

fn letters(text: &str) -> usize {
    text.chars().filter(|c| !c.is_whitespace()).count()
}

// ---------------------------------------------------------------- pohon → Markdown

fn squeeze(text: &str) -> String {
    text.split_whitespace().collect::<Vec<_>>().join(" ")
}

/// Merapikan spasi di tiap baris; baris baru (dari <br>) dipertahankan.
fn tidy(text: &str) -> String {
    text.split(BR).map(squeeze).filter(|l| !l.is_empty()).collect::<Vec<_>>().join("\n")
}

const BR: char = '\u{1}'; // penanda <br> selama teks dirangkai
const TRACKING: &[&str] = &["fbclid", "gclid", "dclid", "msclkid", "igshid", "mc_cid", "mc_eid", "yclid"];

/// Alamat lengkap tanpa parameter pelacak dan fragmen. None untuk javascript:, data:, dan sejenisnya.
fn clean_url(base: &Url, href: &str) -> Option<String> {
    let mut u = base.join(href.trim()).ok()?;
    if !matches!(u.scheme(), "http" | "https") {
        return None;
    }
    u.set_fragment(None);
    let tracked = |k: &str| k.starts_with("utm_") || has(TRACKING, k);
    if u.query_pairs().any(|(k, _)| tracked(&k)) {
        let query = u.query().unwrap_or("").split('&');
        let keep: Vec<&str> = query.filter(|p| !tracked(p.split('=').next().unwrap_or(""))).collect();
        let keep = keep.join("&");
        u.set_query((!keep.is_empty()).then_some(&keep));
    }
    Some(u.as_str().replace('(', "%28").replace(')', "%29"))
}

struct Writer<'a> {
    doc: &'a Doc,
    base: &'a Url,
    seen: HashSet<String>, // tautan yang sudah ditulis: berikutnya cukup teksnya
    images: usize,
}

impl Writer<'_> {
    fn link(&mut self, id: usize, text: String) -> String {
        let node = &self.doc.nodes[id];
        let text = squeeze(&text.replace(BR, " "));
        let Some(href) = node.attr("href") else { return text };
        if let Some(contact) = href.strip_prefix("mailto:").or(href.strip_prefix("tel:")) {
            let contact = contact.split('?').next().unwrap_or("");
            return if text.is_empty() || text.contains(contact) { text } else { format!("{text} ({contact})") };
        }
        let label = node.attr("aria-label").or(node.attr("title")).unwrap_or("");
        let text = if text.is_empty() { squeeze(label) } else { text };
        if text.is_empty() || href.is_empty() || href.starts_with('#') {
            return text;
        }
        match clean_url(self.base, href) {
            Some(url) if text.trim_end_matches('/') == url.trim_end_matches('/') => text,
            Some(url) if self.seen.insert(url.clone()) => format!("[{}]({url})", text.replace(['[', ']'], "")),
            _ => text,
        }
    }

    fn image(&mut self, node: &Node) -> String {
        let alt = squeeze(node.attr("alt").unwrap_or(""));
        let small = |k: &str| node.attr(k).and_then(|v| v.parse::<f32>().ok()).is_some_and(|v| v < 60.0);
        let src = node.attr("data-src").or(node.attr("src")).unwrap_or("");
        if alt.is_empty() || small("width") || small("height") || self.images >= MAX_IMAGES {
            return String::new();
        }
        let Some(url) = clean_url(self.base, src) else { return String::new() };
        if !self.seen.insert(url.clone()) {
            return String::new();
        }
        self.images += 1;
        format!("![{}]({url})", alt.replace(['[', ']'], ""))
    }

    /// Isi elemen sebagai satu teks; batas antar blok menjadi spasi.
    fn inline(&mut self, id: usize, in_link: bool, out: &mut String) {
        let doc = self.doc;
        let node = &doc.nodes[id];
        if node.drop {
            return;
        }
        match node.tag.as_str() {
            "" => out.push_str(&node.text.replace(BR, " ")),
            "br" => out.push(BR),
            "wbr" | "hr" => {}
            "img" if in_link => out.push_str(node.attr("alt").unwrap_or("")),
            "img" => out.push_str(&self.image(node)),
            "a" if !in_link => {
                let mut text = String::new();
                self.kids_inline(id, true, &mut text);
                let link = self.link(id, text);
                if out.ends_with(')') {
                    out.push(' '); // <a>…</a><a>…</a> tanpa spasi
                }
                out.push_str(&link);
            }
            "code" | "kbd" | "samp" if !in_link => {
                let mut text = String::new();
                self.kids_inline(id, true, &mut text);
                let text = squeeze(&text.replace(BR, " "));
                if !text.is_empty() {
                    out.push_str(&format!("`{text}`"));
                }
            }
            tag => {
                let gap = has(BLOCK, tag);
                if gap {
                    out.push(' ');
                }
                self.kids_inline(id, in_link, out);
                if gap {
                    out.push(' ');
                }
            }
        }
    }

    fn kids_inline(&mut self, id: usize, in_link: bool, out: &mut String) {
        let doc = self.doc;
        for &k in &doc.nodes[id].kids {
            self.inline(k, in_link, out);
        }
    }

    fn flat(&mut self, id: usize) -> String {
        let mut text = String::new();
        self.kids_inline(id, false, &mut text);
        squeeze(&text.replace(BR, " "))
    }

    /// Anak-anak elemen sebagai deretan blok Markdown.
    fn blocks(&mut self, id: usize, out: &mut Vec<String>) {
        let doc = self.doc;
        let mut run = String::new();
        for &k in &doc.nodes[id].kids {
            let node = &doc.nodes[k];
            if node.drop {
                continue;
            }
            if !node.blocky {
                self.inline(k, false, &mut run);
                continue;
            }
            push(out, tidy(&std::mem::take(&mut run)));
            self.block(k, out);
        }
        push(out, tidy(&run));
    }

    fn block(&mut self, id: usize, out: &mut Vec<String>) {
        let doc = self.doc;
        let node = &doc.nodes[id];
        match node.tag.as_str() {
            "h1" | "h2" | "h3" | "h4" | "h5" | "h6" => {
                let text = self.flat(id);
                if !text.is_empty() {
                    out.push(format!("{} {text}", "#".repeat(usize::from(node.tag.as_bytes()[1] - b'0'))));
                }
            }
            "hr" => {}
            "ul" | "ol" | "menu" | "dir" => {
                let list = self.list(id);
                push(out, list);
            }
            "table" => self.table(id, out),
            "pre" => {
                let mut text = String::new();
                self.raw_text(id, &mut text);
                let text = text.trim_matches('\n').trim_end();
                if !text.is_empty() {
                    let fence = if text.contains("```") { "````" } else { "```" };
                    out.push(format!("{fence}\n{text}\n{fence}"));
                }
            }
            "blockquote" => {
                let mut inner = Vec::new();
                self.blocks(id, &mut inner);
                let quote: Vec<String> = inner.join("\n\n").lines().map(|l| format!("> {l}").trim_end().into()).collect();
                push(out, quote.join("\n"));
            }
            "dt" => {
                let text = self.flat(id);
                if !text.is_empty() {
                    out.push(format!("**{text}**"));
                }
            }
            "a" => {
                // kartu: tautan yang membungkus blok
                if node.all <= 160 {
                    let mut inner = String::new();
                    self.kids_inline(id, true, &mut inner);
                    let link = self.link(id, inner);
                    push(out, link);
                } else {
                    self.blocks(id, out);
                    let link = self.link(id, "Buka".into());
                    if link.starts_with('[') {
                        out.push(link);
                    }
                }
            }
            _ => self.blocks(id, out),
        }
    }

    fn list(&mut self, id: usize) -> String {
        let doc = self.doc;
        let node = &doc.nodes[id];
        let mut number: i64 = node.attr("start").and_then(|s| s.parse().ok()).unwrap_or(1);
        let mut lines = Vec::new();
        for &k in &node.kids {
            let kid = &doc.nodes[k];
            if kid.drop || (kid.tag.is_empty() && kid.text.trim().is_empty()) {
                continue;
            }
            let mut inner = Vec::new();
            if kid.tag == "li" {
                self.blocks(k, &mut inner);
            } else if kid.blocky {
                self.block(k, &mut inner);
            } else {
                let mut text = String::new();
                self.inline(k, false, &mut text);
                push(&mut inner, tidy(&text));
            }
            if inner.is_empty() {
                continue;
            }
            let mark = if node.tag == "ol" { format!("{number}. ") } else { "- ".into() };
            number = number.saturating_add(1);
            lines.push(format!("{mark}{}", inner.join("\n").replace('\n', "\n  ")));
        }
        lines.join("\n")
    }

    /// Baris tabel (tanpa tabel di dalam sel) dan apakah ada tabel bersarang.
    fn rows(&self, id: usize, rows: &mut Vec<usize>) {
        for &k in &self.doc.nodes[id].kids {
            let kid = &self.doc.nodes[k];
            match kid.tag.as_str() {
                _ if kid.drop => {}
                "tr" => rows.push(k),
                "tbody" | "thead" | "tfoot" => self.rows(k, rows),
                _ => {}
            }
        }
    }

    fn nested_table(&self, id: usize) -> bool {
        let mut todo = self.doc.nodes[id].kids.clone();
        while let Some(k) = todo.pop() {
            if self.doc.nodes[k].tag == "table" {
                return true;
            }
            if self.doc.nodes[k].blocky {
                todo.extend(&self.doc.nodes[k].kids);
            }
        }
        false
    }

    fn table(&mut self, id: usize, out: &mut Vec<String>) {
        let doc = self.doc;
        let mut rows = Vec::new();
        self.rows(id, &mut rows);
        let cells = |r: usize| -> Vec<usize> {
            let kids = doc.nodes[r].kids.iter().copied();
            kids.filter(|&k| !doc.nodes[k].drop && matches!(doc.nodes[k].tag.as_str(), "td" | "th")).collect()
        };
        let widest = rows.iter().map(|&r| cells(r).len()).max().unwrap_or(0);
        let role = doc.nodes[id].attr("role");
        if widest < 2 || matches!(role, Some("presentation" | "none")) || self.nested_table(id) {
            return self.blocks(id, out); // tabel untuk tata letak
        }
        for &k in &doc.nodes[id].kids {
            if doc.nodes[k].tag == "caption" && !doc.nodes[k].drop {
                let caption = self.flat(k);
                push(out, caption);
            }
        }
        let mut lines: Vec<Vec<String>> = Vec::new();
        for r in rows {
            let mut line = Vec::new();
            for c in cells(r) {
                line.push(self.flat(c).replace('|', "\\|"));
                let span: usize = doc.nodes[c].attr("colspan").and_then(|v| v.parse().ok()).unwrap_or(1);
                line.extend((1..span.min(MAX_COLUMNS)).map(|_| String::new()));
            }
            line.truncate(MAX_COLUMNS);
            if line.iter().any(|c| !c.is_empty()) {
                lines.push(line);
            }
        }
        let columns = lines.iter().map(Vec::len).max().unwrap_or(0);
        let mut text = Vec::new();
        for (i, mut line) in lines.into_iter().enumerate() {
            line.resize(columns, String::new());
            text.push(format!("|{}|", line.join("|")));
            if i == 0 {
                text.push(format!("|{}", "-|".repeat(columns)));
            }
        }
        push(out, text.join("\n"));
    }

    fn raw_text(&self, id: usize, out: &mut String) {
        for &k in &self.doc.nodes[id].kids {
            let kid = &self.doc.nodes[k];
            match kid.tag.as_str() {
                _ if kid.drop => {}
                "" => out.push_str(&kid.text),
                "br" => out.push('\n'),
                tag => {
                    self.raw_text(k, out);
                    if has(BLOCK, tag) && !out.ends_with('\n') {
                        out.push('\n');
                    }
                }
            }
        }
    }
}

fn push(out: &mut Vec<String>, text: String) {
    if !text.is_empty() {
        out.push(text);
    }
}

// ---------------------------------------------------------------- hasil

#[derive(Debug, Default, PartialEq)]
pub enum Wall {
    #[default]
    None,
    /// Isi dimuat JavaScript: tidak terbaca tanpa mesin browser.
    JavaScript,
    /// Situs meminta bukti bahwa pembacanya manusia. Tidak dilewati.
    Human,
}

#[derive(Debug, Default)]
pub struct Page {
    pub title: String,
    pub description: String,
    pub blocks: Vec<String>,
    pub wall: Wall,
    pub cut: bool,
}

const JS_HINTS: &[&str] = &["enable javascript", "aktifkan javascript", "javascript is required", "requires javascript",
    "need to enable javascript", "javascript is disabled", "javascript to run"];
const HUMAN_HINTS: &[&str] = &["just a moment...", "attention required! | cloudflare", "verify you are human",
    "verifying you are human", "checking your browser before", "are you a robot", "unusual traffic from your"];
const APP_ROOTS: &[&str] = &["root", "app", "__next", "__nuxt", "___gatsby", "svelte", "app-root", "main-app"];

fn meta(nodes: &[Node], names: &[&str]) -> String {
    let find = |name: &str| {
        let node = nodes.iter().find(|n| n.tag == "meta" && (n.attr("property") == Some(name) || n.attr("name") == Some(name)));
        node.and_then(|n| n.attr("content")).map(squeeze).filter(|t| !t.is_empty())
    };
    names.iter().find_map(|n| find(n)).unwrap_or_default().chars().take(500).collect()
}

/// `everything`: seluruh halaman termasuk menu, tanpa memilih isi utama.
pub fn extract(html: &str, base: &Url, everything: bool) -> Page {
    let tree = parse(html);
    let Tree { nodes, title, script_bytes, scripts, full, .. } = tree;
    let base = nodes.iter().find(|n| n.tag == "base").and_then(|n| n.attr("href")).and_then(|h| base.join(h).ok()).unwrap_or(base.clone());
    let mut doc = Doc { nodes };
    let render = |doc: &Doc, from: usize| {
        let mut w = Writer { doc, base: &base, seen: HashSet::new(), images: 0 };
        let mut blocks = Vec::new();
        w.blocks(from, &mut blocks);
        blocks
    };
    let size = |blocks: &[String]| blocks.iter().map(|b| letters(b)).sum::<usize>();
    doc.measure(everything);
    let mut blocks = render(&doc, if everything { 0 } else { doc.main_node() });
    if !everything && size(&blocks) < 200 {
        // hampir semuanya terbuang: lebih baik lengkap daripada kosong
        doc.measure(true);
        let all = render(&doc, 0);
        if size(&all) > 2 * size(&blocks) {
            blocks = all;
        }
    }
    let text = size(&blocks);
    let mut title = squeeze(&title);
    if title.is_empty() {
        title = meta(&doc.nodes, &["og:title", "twitter:title"]);
    }
    let lower = blocks.join("\n").to_lowercase();
    let noscript = |hint: &str| {
        let has_hint = |id: usize| {
            let w = Writer { doc: &doc, base: &base, seen: HashSet::new(), images: 0 };
            let mut t = String::new();
            w.raw_text(id, &mut t);
            t.to_lowercase().contains(hint)
        };
        (0..doc.nodes.len()).filter(|&i| doc.nodes[i].tag == "noscript").take(5).any(has_hint)
    };
    let app_root = || doc.nodes.iter().any(|n| {
        n.tag == "div" && n.weight == 0 && n.attr("id").is_some_and(|id| has(APP_ROOTS, id))
    });
    let mut wall = Wall::None;
    if text < 800 && HUMAN_HINTS.iter().any(|h| lower.contains(h) || title.to_lowercase().starts_with(h)) {
        wall = Wall::Human;
    } else if scripts > 0 && text < 1500 {
        let hinted = JS_HINTS.iter().any(|h| lower.contains(h) || noscript(h));
        let shell = text < 300 && (app_root() || script_bytes > 20_000 || scripts >= 5);
        if (text < 300 && hinted) || shell || app_root() && hinted {
            wall = Wall::JavaScript;
        }
    }
    // judul sudah dikirim terpisah
    if blocks.first().and_then(|b| b.strip_prefix("# ")).is_some_and(|h| title.contains(h)) {
        blocks.remove(0);
    }
    Page { title: title.chars().take(300).collect(), description: meta(&doc.nodes, &["description", "og:description"]), blocks, wall, cut: full }
}

/// Blok digabung menjadi bagian sepanjang paling banyak `limit` huruf, dipotong di batas paragraf bila bisa.
pub fn split(blocks: &[String], limit: usize) -> Vec<String> {
    let mut parts: Vec<String> = Vec::new();
    let (mut now, mut size) = (String::new(), 0);
    let mut put = |piece: &str, gap: &str| {
        let len = piece.chars().count();
        if size > 0 && size + gap.len() + len > limit {
            parts.push(std::mem::take(&mut now));
            size = 0;
        }
        if size > 0 {
            now.push_str(gap);
            size += gap.len();
        }
        now.push_str(piece);
        size += len;
    };
    for block in blocks {
        if block.chars().count() <= limit {
            put(block, "\n\n");
            continue;
        }
        for (i, line) in block.lines().enumerate() {
            let chars: Vec<char> = line.chars().collect();
            for (j, piece) in chars.chunks(limit).enumerate() {
                put(&piece.iter().collect::<String>(), if j > 0 { "" } else if i > 0 { "\n" } else { "\n\n" });
            }
        }
    }
    if !now.is_empty() || parts.is_empty() {
        parts.push(now);
    }
    parts
}
