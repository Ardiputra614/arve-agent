---
name: poster-sosmed
description: Rakit poster/konten gambar sosmed sebagai HTML lalu foto dengan Chrome headless (feed IG 1080x1350, story 1080x1920, persegi). Adegan 3D dari AI gambar gratis tanpa tulisan; judul, pill, maskot, CTA dari HTML agar tulisan selalu benar. Pakai saat diminta membuat poster, konten visual, atau gambar untuk Instagram/sosmed.
---
# Poster sosmed (HTML + Chrome, adegan AI gratis)

Prinsip: **AI hanya membuat adegan tanpa tulisan.** Semua teks (brand, pill, judul, balon kata, CTA) ditulis di HTML,
jadi ejaan dan tata letak selalu benar dan sama tiap kali.

## Ukuran
- Feed IG 1080x1350 (4:5, utama) · persegi 1080x1080 · story/reels 1080x1920.
- Story: atas ±230px dan bawah ±300px tertutup UI Instagram → di CSS set `--top:230px;--bot:300px`.

## Alur
1. **Brief.** Ambil dari memori/profil brand: nama/logo, warna (latar gelap + 1 aksen), font, akun sosmed,
   maskot (file PNG di folder kerja, mis. `brand/maskot-*.png`). Judul maks ±8 kata, satu kata aksen.
   Kalau brand belum ada di memori, tanya SEKALI lalu `remember`.
2. **Adegan AI (opsional, gratis).** `generate_image` dengan prompt Inggris, size `1024x1024`, path `poster/<slug>/adegan.png`.
   Pola prompt: `isometric 3D illustration of <objek konkret dari tema>, soft clay render, rounded shapes,
   soft studio lighting, <warna latar brand, mis. deep navy blue> plain background, centered, NO text, no letters,
   no numbers, no logo, no watermark`. Satu objek utama yang jelas; jangan minta tulisan apa pun.
   - Bila `generate_image` belum aktif/gagal: pakai ilustrasi SVG isometrik bawaan template (fungsi `box`), atau
     foto/ilustrasi yang diberikan pengguna. Jangan menunggu; poster tetap jadi.
   - Gambar mentah ikut terkirim ke chat; itu normal, poster jadi menyusul.
3. **Rakit HTML.** `write_file` ke `poster/<slug>/poster.html` dari TEMPLATE di bawah. Ubah hanya: variabel `:root`
   (ukuran, warna), teks brand/pill/judul/CTA, `<b>` kata aksen, isi `.adegan` (`<img src="adegan.png">` atau
   `<svg id="iso">`), maskot+balon bila ada. Path gambar relatif terhadap file HTML. Font brand: taruh TTF di `fonts/`
   folder kerja (mis. Poppins-ExtraBold.ttf, Poppins-SemiBold.ttf); tanpa itu dipakai font sistem.
   Untuk ilustrasi SVG: ganti isi blok "Ilustrasi isometrik" dengan balok-balok `box(x,y,z,w,d,h,warna)` yang
   menggambarkan tema (rak, kotak, kasir, tablet, toko).
4. **Render.** Jalankan `pwd` sekali untuk path absolut folder kerja, lalu SATU perintah:
   `google-chrome --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --hide-scrollbars
   --window-size=1080,1350 --virtual-time-budget=4000 --screenshot=poster/<slug>/poster.png
   file://<pwd>/poster/<slug>/poster.html`
   (story: `--window-size=1080,1920`). Program lain yang setara: `chromium`, `chrome-headless-shell`.
5. **Cek.** `view_image poster/<slug>/poster.png`. Spanduk merah "TEKS TERPOTONG" = perbaiki (pendekkan teks,
   kecilkan font) lalu render ulang. Cek juga: judul terbaca dari jauh, adegan tidak menabrak teks, kontras cukup.
6. **Kirim.** `send_to_user poster/<slug>/poster.png` dengan caption singkat (masuk ke chat dan Dokumen).
   Tawarkan caption IG (hook, 1 ide, CTA, 3–5 hashtag). Posting/menjadwalkan HANYA setelah pengguna setuju
   (lihat skill sosmed-iklan untuk Buffer).

## Kalau gagal
- `google-chrome` tidak ada / "tidak terpasang": minta pengguna memasang Chrome di server (bukan oleh agent):
  `wget https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb && sudo apt install -y ./google-chrome-stable_current_amd64.deb`
  (Chromium versi snap di Ubuntu tidak cocok untuk sandbox). Lalu `sudo apt install -y fonts-noto-color-emoji fonts-inter` untuk font.
- Chrome crash / "out of memory": minta pengguna menaikkan `ARVE_CHILD_MEM_MB=2048` di `.env` lalu restart.
- "tidak ada di allowlist" (server tanpa sandbox): minta pengguna menambah `ARVE_SHELL_ALLOW=google-chrome`.
- Generator gambar gratis: Pollinations (key gratis di enter.pollinations.ai) → `.env`:
  `ARVE_IMAGE_BASE_URL=https://gen.pollinations.ai/v1`, `ARVE_IMAGE_API_KEY=sk_…`, `ARVE_IMAGE_MODEL=flux`.
  Agent tidak pernah membaca/menulis key; pengguna yang mengisinya.

## Gaya
- Satu titik fokus, judul besar (80–96px di lebar 1080), maks 2 bobot font, banyak ruang kosong.
- Warna: latar gelap dari warna brand, aksen terang untuk satu kata judul + pill. CTA pill putih di bawah tengah.
- Seri konten: pakai template & warna yang sama tiap poster supaya feed rapi; ganti judul dan adegan saja.

## TEMPLATE (salin utuh, lalu ubah bagian yang ditandai)
```html
<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<!-- Poster sosmed dirakit dengan HTML/CSS. Ukuran: ubah --w/--h (feed 1080x1350, story 1080x1920, persegi 1080x1080). -->
<style>
@font-face{font-family:Brand;src:url(../../fonts/Poppins-ExtraBold.ttf);font-weight:800}
@font-face{font-family:Brand;src:url(../../fonts/Poppins-SemiBold.ttf);font-weight:600}
:root{
  --w:1080px;--h:1350px;            /* ukuran kanvas */
  --bg1:#0a1a45;--bg2:#1747b5;      /* gradasi latar */
  --aksen:#ffd23f;                  /* warna aksen: kata terakhir judul, pill */
  --teks:#ffffff;--gelap:#0a1a45;
  --m:86px;                         /* margin aman ±8% */
  --top:var(--m);--bot:var(--m);    /* story: --top:230px; --bot:300px (area UI Instagram) */
  --font:Brand,"Poppins","Montserrat","Inter","DejaVu Sans",sans-serif;
}
*{box-sizing:border-box;margin:0}
html,body{width:var(--w);height:var(--h);overflow:hidden}
body{font-family:var(--font);color:var(--teks);position:relative;
  background:radial-gradient(60% 45% at 88% 8%,color-mix(in srgb,var(--bg2) 70%,#fff 30%) 0,transparent 70%),
             radial-gradient(45% 35% at 5% 92%,color-mix(in srgb,var(--aksen) 30%,transparent) 0,transparent 70%),
             linear-gradient(170deg,var(--bg1) 0%,var(--bg2) 100%)}
.titik{position:absolute;right:var(--m);top:calc(var(--top) + 8px);width:150px;height:90px;opacity:.35;
  background:radial-gradient(circle,#fff 2.5px,transparent 3px) 0 0/22px 22px}
.isi{position:absolute;inset:var(--top) var(--m) var(--bot);display:flex;flex-direction:column}
.brand{font-weight:800;font-size:40px;letter-spacing:-.5px;display:flex;align-items:center;gap:14px}
.brand img{height:56px}
.pill{align-self:flex-start;margin-top:22px;background:var(--aksen);color:var(--gelap);font-weight:800;
  font-size:26px;letter-spacing:.5px;padding:12px 28px;border-radius:999px}
h1{margin-top:30px;font-weight:800;font-size:92px;line-height:1.04;letter-spacing:-2px;max-height:3.2em}
h1 b{color:var(--aksen);font-weight:800}
.adegan{flex:1;position:relative;margin:18px calc(var(--m) * -.6) 0;min-height:260px}
.adegan img,.adegan svg{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;
  -webkit-mask-image:radial-gradient(closest-side,#000 72%,transparent 100%);mask-image:radial-gradient(closest-side,#000 72%,transparent 100%)}
.adegan svg{-webkit-mask-image:none;mask-image:none}
.maskot{position:absolute;right:calc(var(--m) * -.4);bottom:0;width:36%}
.balon{position:absolute;right:30%;bottom:46%;max-width:46%;background:#fff;color:#111;font-weight:600;
  font-size:28px;line-height:1.25;padding:20px 24px;border-radius:26px;box-shadow:0 14px 30px rgba(0,0,0,.25)}
.balon:after{content:"";position:absolute;right:-14px;bottom:18px;border:16px solid transparent;border-left-color:#fff}
.balon b{color:var(--bg2)}
.cta{align-self:center;margin-top:26px;background:var(--teks);color:var(--gelap);font-weight:800;font-size:26px;
  padding:16px 34px;border-radius:999px;box-shadow:0 10px 24px rgba(0,0,0,.2)}
.peringatan{position:absolute;left:0;right:0;top:0;background:#e11;color:#fff;font:700 28px sans-serif;padding:10px;text-align:center}
</style></head>
<body>
<div class="titik"></div>
<div class="isi">
  <div class="brand">ARVEPoS</div>                     <!-- atau: <img src="../../brand/logo.png"> -->
  <div class="pill">SEGERA HADIR</div>                  <!-- hapus bila tidak perlu -->
  <h1>Stok barang sering nggak <b>cocok?</b></h1>       <!-- kata aksen dalam <b> -->
  <div class="adegan">
    <!-- adegan AI tanpa tulisan: <img src="adegan.png">  |  tanpa AI: <svg id="iso"></svg> -->
    <svg id="iso" viewBox="0 0 1000 700"></svg>
    <!-- maskot opsional:
    <img class="maskot" src="../../brand/maskot-senyum.png">
    <div class="balon">Cek stok cukup <b>sekali klik</b>!</div> -->
  </div>
  <div class="cta">Ikuti @arvepos</div>
</div>
<script>
// Ilustrasi isometrik tanpa AI (hapus bila memakai adegan.png)
(function(){
  var s=document.getElementById("iso"); if(!s) return;
  var C=Math.cos(Math.PI/6),S=0.5,out="";
  function sh(h,f){var n=parseInt(h.slice(1),16),r=n>>16,g=n>>8&255,b=n&255;
    function m(v){return Math.round(f>1?v+(255-v)*(f-1):v*f)}return"rgb("+m(r)+","+m(g)+","+m(b)+")"}
  function P(x,y,z){return[500+(x-y)*C,330+(x+y)*S-z]}            // titik 3D → 2D
  function poly(pts,c){out+='<polygon points="'+pts.map(function(p){return p.join(",")}).join(" ")+'" fill="'+c+'"/>'}
  function box(x,y,z,w,d,h,c){                                         // balok: posisi x,y,z ukuran w,d,h
    poly([P(x,y+d,z),P(x+w,y+d,z),P(x+w,y+d,z+h),P(x,y+d,z+h)],sh(c,.78));
    poly([P(x+w,y,z),P(x+w,y+d,z),P(x+w,y+d,z+h),P(x+w,y,z+h)],sh(c,.6));
    poly([P(x,y,z+h),P(x+w,y,z+h),P(x+w,y+d,z+h),P(x,y+d,z+h)],sh(c,1.15))}
  out+='<ellipse cx="500" cy="560" rx="420" ry="90" fill="rgba(0,0,0,.22)"/>';
  box(-260,-120,0,520,240,14,"#2b5fd9");                               // alas
  box(-240,-100,14,40,200,300,"#9fb3d9"); box(200,-100,14,40,200,300,"#9fb3d9");  // tiang rak
  [14,124,234].forEach(function(z){box(-240,-100,z+96,480,200,10,"#c9d6f0")});   // papan rak
  var w="#e9b36a",k="#d99a4e";
  box(-190,-60,24,110,110,90,w);box(-60,-60,24,110,110,90,k);box(70,-60,24,90,110,70,w);
  box(-180,-60,134,100,110,80,k);box(-50,-60,134,140,110,95,w);
  box(-200,-60,244,120,110,70,w);box(-40,-60,244,90,110,60,k);box(80,-60,244,80,110,85,w);
  box(330,40,14,22,150,210,"#1d2a4d"); box(334,44,20,14,142,200,"#3a7bff");          // tablet berdiri
  [[60,0.9],[100,1.4],[140,1.1],[180,1.7]].forEach(function(v,i){box(346,v[0],28,4,24,v[1]*90,"#ffd23f")});
  box(-420,120,14,90,90,70,"#ff6b6b"); box(-420,120,84,90,90,8,"#fff");              // kotak kecil merah
  s.innerHTML=out;
})();
// Cek: judul terlalu panjang → kecilkan; tetap meluap → spanduk merah supaya ketahuan saat dicek.
(function(){
  var h=document.querySelector("h1"),f=parseFloat(getComputedStyle(h).fontSize);
  while(h.scrollHeight>h.clientHeight+2&&f>48){f-=3;h.style.fontSize=f+"px"}
  var bad=[].slice.call(document.querySelectorAll("h1,.pill,.cta,.balon,.brand")).filter(function(e){
    var r=e.getBoundingClientRect();return r.right>innerWidth-20||r.bottom>innerHeight-20||e.scrollHeight>e.clientHeight+2});
  if(bad.length){var d=document.createElement("div");d.className="peringatan";
    d.textContent="TEKS TERPOTONG: "+bad.map(function(e){return e.className||e.tagName}).join(", ");document.body.appendChild(d)}
})();
</script>
</body></html>
```
