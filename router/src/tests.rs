use super::*;

/// Penyedia palsu: menjawab setiap permintaan dengan `response` mentah setelah `delay`.
fn upstream(response: &'static str, delay: u64) -> (String, Arc<Mutex<Vec<(String, String)>>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let url = format!("http://{}/v1", listener.local_addr().unwrap());
    let seen = Arc::new(Mutex::new(Vec::new()));
    let log = seen.clone();
    std::thread::spawn(move || {
        for stream in listener.incoming().flatten() {
            let log = log.clone();
            std::thread::spawn(move || {
                let req = read_request(&stream).unwrap();
                log.lock().unwrap().push((req.auth, String::from_utf8_lossy(&req.body).into_owned()));
                std::thread::sleep(Duration::from_secs(delay));
                let _ = (&stream).write_all(response.as_bytes());
            });
        }
    });
    (url, seen)
}

const OK: &str = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n{\"choices\":[{\"message\":{\"content\":\"halo\"}}]}";
const SSE: &str = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n: antre\n\ndata: {\"choices\":[{\"delta\":{\"content\":\"hai\"}}]}\n\ndata: [DONE]\n\n";
const LIMIT: &str = "HTTP/1.1 429 Too Many Requests\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: 29\r\n\r\n{\"error\":{\"message\":\"limit\"}}";
const SSE_ERROR: &str = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\ndata: {\"error\":{\"message\":\"penuh\"}}\n\n";

fn state() -> State {
    State { dir: std::env::temp_dir(), cooling: Mutex::new(HashMap::new()), active: AtomicUsize::new(0), reader: read::Reader::default() }
}

fn env(pairs: &[(&str, &str)]) -> Env {
    pairs.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}

const LIMITS: Limits = Limits { slow: Duration::from_secs(1), total: Duration::from_secs(5) };

fn ask(stream: bool) -> Value {
    json!({"model": "kerja", "stream": stream, "messages": [{"role": "user", "content": "halo"}]})
}

fn text(success: Success) -> String {
    match success.reply.answer {
        Answer::Full(b) => String::from_utf8(b).unwrap(),
        Answer::Stream(first, rest) => {
            let mut all = first;
            rest.iter().for_each(|c| all.extend(c.unwrap()));
            String::from_utf8(all).unwrap()
        }
    }
}

/// `custom` menunjuk penyedia pertama, `ollama` diganti penyedia kedua lewat entri custom kedua.
fn custom_env(url: &str, keys: &[&str]) -> Env {
    let mut e = env(&[("ARVE_BASE_URL", url), ("ARVE_API_KEY", keys[0])]);
    for (i, k) in keys.iter().enumerate().skip(1) {
        e.insert(format!("ARVE_API_KEY_{}", i + 1), k.to_string());
    }
    e
}

#[test]
fn second_key_answers_when_the_first_is_limited_and_it_rests() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let url = format!("http://{}/v1", listener.local_addr().unwrap());
    let seen = Arc::new(Mutex::new(Vec::new()));
    let log = seen.clone();
    std::thread::spawn(move || {
        for stream in listener.incoming().flatten() {
            let req = read_request(&stream).unwrap();
            log.lock().unwrap().push(req.auth.clone());
            let out = if req.auth == "Bearer satu" { LIMIT } else { OK };
            let _ = (&stream).write_all(out.as_bytes());
        }
    });
    let (state, env) = (state(), custom_env(&url, &["satu", "dua"]));
    let entries = vec!["custom:m".to_string()];
    let first = route(&state, &env, &entries, &ask(false), LIMITS).unwrap();
    assert!(text(first).contains("halo"));
    route(&state, &env, &entries, &ask(false), LIMITS).unwrap();
    assert_eq!(*seen.lock().unwrap(), ["Bearer satu", "Bearer dua", "Bearer dua"]);
}

#[test]
fn next_model_answers_after_error_slow_or_stream_error() {
    let (fast, _) = upstream(SSE, 0);
    for (bad, delay, why) in [(LIMIT, 0, "HTTP 429: limit"), (SSE, 3, "lambat"), (SSE_ERROR, 0, "penuh")] {
        let (slow, _) = upstream(bad, delay);
        let mut e = env(&[("ARVE_BASE_URL", &slow), ("ARVE_API_KEY", "k")]);
        // penyedia kedua: ollama diarahkan ke penyedia palsu lewat target buatan
        e.insert("DEEPSEEK_API_KEY".into(), "d".into());
        let entries = vec!["custom:a".to_string(), format!("test:{fast}")];
        let ok = route(&state(), &e, &entries, &ask(true), LIMITS).unwrap_or_else(|x| panic!("{why}: {x}"));
        assert!(ok.note.contains(why), "{}", ok.note);
        assert!(text(ok).contains("hai"));
    }
}

#[test]
fn all_failing_names_every_model() {
    let (bad, _) = upstream(LIMIT, 0);
    let env = custom_env(&bad, &["k"]);
    let entries = vec!["custom:a".to_string(), "groq".to_string(), "chatgpt:x".to_string()];
    let err = route(&state(), &env, &entries, &ask(false), LIMITS).err().unwrap();
    assert!(err.contains("custom:a: HTTP 429"), "{err}");
    assert!(err.contains("groq: GROQ_API_KEY belum diisi"), "{err}");
    assert!(err.contains("chatgpt:x: login ChatGPT"), "{err}");
}

#[test]
fn cache_marks_only_reach_providers_that_know_them() {
    let req = json!({"model": "kerja", "cache_control": {"type": "ephemeral"}, "messages": [
        {"role": "system", "content": [{"type": "text", "text": "s", "cache_control": {"type": "ephemeral"}}]}]});
    let keys = env(&[("DEEPSEEK_API_KEY", "d"), ("OPENROUTER_API_KEY", "o")]);
    let plain = body_for(&req, &resolve("deepseek", &keys).unwrap());
    assert_eq!(plain["messages"][0]["content"], "s");
    assert!(plain.get("cache_control").is_none());
    let claude = body_for(&req, &resolve("openrouter", &keys).unwrap());
    assert_eq!(claude["messages"][0]["content"][0]["cache_control"]["type"], "ephemeral");
    assert_eq!(claude["model"], "anthropic/claude-sonnet-4.5");
}

#[test]
fn limit_wording_counts_as_limit_and_the_pause_grows() {
    assert_eq!(classify(413, "HTTP 413: Limit 6000 tokens per minute"), 429);
    assert_eq!(classify(400, "maximum context length exceeded"), 400);
    assert_eq!(classify(402, "insufficient credit"), 402);
    let pauses: Vec<u64> = (0..7).map(|n| rest_for(429, None, n)).collect();
    assert_eq!(pauses, [15, 30, 60, 120, 240, 300, 300]);
    assert_eq!(rest_for(429, Some(90), 4), 90);
}

#[test]
fn empty_stream_moves_to_the_next_model() {
    let (empty, _) = upstream("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\ndata: [DONE]\n\n", 0);
    let (good, _) = upstream(SSE, 0);
    let entries = vec![format!("test:{empty}"), format!("test:{good}")];
    let ok = route(&state(), &Env::new(), &entries, &ask(true), LIMITS).unwrap();
    assert!(ok.note.contains("jawaban kosong"), "{}", ok.note);
}

#[test]
fn env_file_and_keys() {
    let e = parse_env("# x\nexport GROQ_API_KEY=\"a\"\nGROQ_API_KEY_3 = c\n");
    assert_eq!(resolve("groq:llama", &e).unwrap().keys, ["a", "c"]);
    assert!(resolve("nope:x", &e).is_err());
}

#[test]
fn google_login_is_used_only_without_an_api_key_and_while_fresh() {
    let dir = std::env::temp_dir().join(format!("arve-router-gemini-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let write = |expires: u64| {
        let body = json!({"access_token": "tok", "project_id": "proj", "expires_at": expires});
        std::fs::write(dir.join("gemini.json"), body.to_string()).unwrap();
    };
    write(4_000_000_000);
    let mut env = load_env(&dir);
    env.remove("GEMINI_API_KEY");
    let t = resolve("gemini", &env).unwrap();
    assert_eq!((t.keys, t.project), (vec!["tok".to_string()], Some("proj".to_string())));
    env.insert("GEMINI_API_KEY".into(), "k".into());
    assert_eq!(resolve("gemini", &env).unwrap().keys, ["k"]);
    write(1);
    assert!(!load_env(&dir).contains_key(GEMINI_TOKEN));
    std::fs::remove_dir_all(dir).unwrap();
}

#[test]
fn server_needs_the_key_and_streams_chunked() {
    let (fast, seen) = upstream(SSE, 0);
    let dir = std::env::temp_dir().join(format!("arve-router-test-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join(".env"), format!("ARVE_BASE_URL={fast}\nARVE_API_KEY=rahasia\n")).unwrap();
    std::fs::write(dir.join("combos.json"), r#"{"kerja": ["custom:m"]}"#).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = listener.local_addr().unwrap();
    let state = Arc::new(State { dir: dir.clone(), cooling: Mutex::new(HashMap::new()), active: AtomicUsize::new(0), reader: read::Reader::default() });
    std::thread::spawn(move || serve(listener, state, "kunci-router-panjang".into()));
    let call = |auth: &str| {
        let body = ask(true).to_string();
        let mut s = TcpStream::connect(addr).unwrap();
        write!(s, "POST /v1/chat/completions HTTP/1.1\r\nAuthorization: Bearer {auth}\r\nContent-Length: {}\r\n\r\n{body}", body.len()).unwrap();
        let mut out = String::new();
        s.read_to_string(&mut out).unwrap();
        out
    };
    assert!(call("salah").starts_with("HTTP/1.1 401"));
    assert!(seen.lock().unwrap().is_empty());
    let out = call("kunci-router-panjang");
    assert!(out.contains("Transfer-Encoding: chunked") && out.contains("hai") && out.ends_with("0\r\n\r\n"), "{out}");
    assert!(out.contains("X-Arve-Router-Model: custom:m"), "{out}");
    // diteruskan dari aplikasi luar: hanya nama combo, bukan penyedia:model
    let body = r#"{"model":"custom:m","messages":[]}"#;
    let mut s = TcpStream::connect(addr).unwrap();
    write!(s, "POST /v1/chat/completions HTTP/1.1\r\nAuthorization: Bearer kunci-router-panjang\r\nX-Arve-External: 1\r\nContent-Length: {}\r\n\r\n{body}", body.len()).unwrap();
    let mut out = String::new();
    s.read_to_string(&mut out).unwrap();
    assert!(out.starts_with("HTTP/1.1 404"), "{out}");
    let seen = seen.lock().unwrap();
    assert_eq!(seen[0].0, "Bearer rahasia");
    assert!(seen[0].1.contains("\"model\":\"m\""), "{}", seen[0].1);
    std::fs::remove_dir_all(dir).unwrap();
}
