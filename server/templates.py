"""Template HTML dashboard (server-rendered, CSS inline)."""
from __future__ import annotations

import html
import json
import re
import urllib.parse
from datetime import datetime, timezone, timedelta

WIB = timezone(timedelta(hours=7))

CSS = """
/* Gaya netral monokrom (konsep Everwyn): kanvas abu terang, panel dan kartu
   putih berbingkai tipis, aksi utama hitam, status berwarna lembut.
   Kontras WCAG AA untuk mode terang dan gelap. */
:root{
  --bg:#fafafa; --surface:#ffffff; --surface-2:#f5f5f5;
  --ink:#0a0a0a; --ink-2:#737373; --line:#e5e5e5;
  --brand:#171717; --brand-2:#2e2e2e; --brand-ink:#fafafa;
  --accent:#16a34a; --accent-bg:rgba(22,163,74,.1); --logo-acc:#4ade80;
  --warn-bg:rgba(234,88,12,.1); --warn-ink:#c2410c;
  --bad:#dc2626; --bad-bg:rgba(225,29,72,.1); --bad-ink:#be123c; --danger-ink:#ffffff;
  --ok:#16a34a; --ok-bg:rgba(22,163,74,.1); --ok-ink:#15803d;
  --brand-soft:rgba(10,10,10,.06);
  --radius:14px; --radius-s:8px;
  --shadow:0 4px 16px rgba(10,10,10,.08);
  --shadow-lift:0 8px 24px rgba(10,10,10,.12);
  --focus:#0a0a0a;
  --ease:cubic-bezier(.2,.7,.3,1);
  --font:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
html[data-theme="dark"]{ --bg:#171717; --surface:#0a0a0a; --surface-2:#262626;
    --ink:#fafafa; --ink-2:#a1a1a1; --line:#2a2a2a;
    --brand:#e5e5e5; --brand-2:#d4d4d4; --brand-ink:#171717;
    --accent:#4ade80; --accent-bg:rgba(74,222,128,.12); --logo-acc:#16a34a;
    --warn-bg:rgba(251,146,60,.12); --warn-ink:#fb923c;
    --bad:#f87171; --bad-bg:rgba(251,113,133,.12); --bad-ink:#fb7185; --danger-ink:#1f0a0a;
    --ok:#4ade80; --ok-bg:rgba(74,222,128,.12); --ok-ink:#4ade80;
    --brand-soft:rgba(250,250,250,.08);
    --shadow:0 4px 16px rgba(0,0,0,.5); --shadow-lift:0 8px 24px rgba(0,0,0,.6);
    --focus:#fafafa; }
@media (prefers-color-scheme:dark){
  html:not([data-theme="light"]):not([data-theme="dark"]){ --bg:#171717; --surface:#0a0a0a; --surface-2:#262626;
    --ink:#fafafa; --ink-2:#a1a1a1; --line:#2a2a2a;
    --brand:#e5e5e5; --brand-2:#d4d4d4; --brand-ink:#171717;
    --accent:#4ade80; --accent-bg:rgba(74,222,128,.12); --logo-acc:#16a34a;
    --warn-bg:rgba(251,146,60,.12); --warn-ink:#fb923c;
    --bad:#f87171; --bad-bg:rgba(251,113,133,.12); --bad-ink:#fb7185; --danger-ink:#1f0a0a;
    --ok:#4ade80; --ok-bg:rgba(74,222,128,.12); --ok-ink:#4ade80;
    --brand-soft:rgba(250,250,250,.08);
    --shadow:0 4px 16px rgba(0,0,0,.5); --shadow-lift:0 8px 24px rgba(0,0,0,.6);
    --focus:#fafafa; }
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{font-family:var(--font);margin:0;color:var(--ink);line-height:1.55;font-size:15px;
  background-color:var(--bg);-webkit-font-smoothing:antialiased}
body.app{font-size:14px}
a{color:var(--ink);text-decoration-color:var(--ink-2);text-underline-offset:3px}
a:hover{text-decoration-color:var(--ink)}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px;border-radius:4px}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.pair-count{font-variant-numeric:tabular-nums;font-weight:600}
.pair-code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  font-size:34px;font-weight:700;letter-spacing:6px;line-height:1.2;margin:0 0 12px;color:var(--ink)}
.pair-actions{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}
.pair-actions button{margin:0}
.pair-wait{margin-top:12px;font-weight:600}
.spin{display:inline-block;width:14px;height:14px;border:2px solid var(--line);
  border-top-color:var(--ink);border-radius:50%;vertical-align:-2px;
  animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.icon-btn{display:inline-flex;align-items:center;justify-content:center;
  width:40px;height:40px;padding:0;border-radius:var(--radius-s)}
.icon-btn svg{margin:0}
header nav a.btn-link{background:var(--brand);color:var(--brand-ink);font-weight:500}
header nav a.btn-link:hover{background:var(--brand-2);color:var(--brand-ink)}
/* --- merek: kotak logo hitam seperti ikon aplikasi --- */
.brand{display:flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none}
.brand:hover{text-decoration:none}
.logo-tile{display:inline-flex;align-items:center;justify-content:center;flex:none;
  width:32px;height:32px;border-radius:8px;background:var(--brand);color:var(--brand-ink)}
.logo-tile svg{width:20px;height:20px}
.logo-tile path+path{fill:var(--logo-acc)}
.brand-t{display:flex;flex-direction:column;line-height:1.2}
.brand-t b{font-size:15px;font-weight:600;color:var(--ink);letter-spacing:0}
.brand-t small{font-size:12px;color:var(--ink-2);font-weight:400}
/* --- halaman publik --- */
.hero{text-align:center;padding:56px 16px 36px}
.hero h2{font-size:36px;line-height:1.15;letter-spacing:-.02em;font-weight:600;margin:0 0 12px}
.hero p{color:var(--ink-2);font-size:17px;max-width:640px;margin:0 auto 22px}
.hero .cta{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
.hero .cta a{display:inline-flex;align-items:center;min-height:44px}
.hero .chips{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:18px}
.hero .chip{font-size:13px;font-weight:500;color:var(--ink-2);
  border:1px solid var(--line);border-radius:999px;padding:4px 12px;background:var(--surface)}
.feat{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.feat .card{margin:0}
.feat h3{margin-top:0}
.feat .f-ico{display:inline-flex;align-items:center;justify-content:center;
  width:40px;height:40px;border-radius:10px;border:1px solid var(--line);
  color:var(--ink);margin-bottom:12px}
.feat .f-ico svg{width:20px;height:20px}
.steps-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
.steps-grid .card{margin:0;text-align:center}
.steps-grid .num{display:inline-flex;align-items:center;justify-content:center;
  width:36px;height:36px;border-radius:50%;background:var(--brand);
  color:var(--brand-ink);font-weight:600;margin-bottom:8px}
.section-t{text-align:center;margin:40px 0 16px}
.skip{position:absolute;left:-9999px;top:0;background:var(--brand);color:var(--brand-ink);
  padding:10px 16px;z-index:40;border-radius:0 0 var(--radius-s) 0}
.skip:focus{left:0;color:var(--brand-ink)}
header{background:var(--surface);color:var(--ink);border-bottom:1px solid var(--line);
  padding:12px 20px;display:flex;gap:8px 18px;align-items:center;flex-wrap:wrap}
header .brand{min-height:44px}
header .brand-t small{display:none}
header nav{display:flex;gap:2px 4px;align-items:center;flex-wrap:wrap}
header nav a{color:var(--ink-2);text-decoration:none;padding:8px 12px;border-radius:var(--radius-s);
  font-size:14px;min-height:40px;display:inline-flex;align-items:center}
header nav a:hover{color:var(--ink);background:var(--surface-2)}
header nav a[aria-current="page"]{color:var(--ink);font-weight:600;background:var(--surface-2)}
header .sp{flex:1}
header .who{color:var(--ink-2);font-size:14px}
header button.ghost{background:var(--surface);color:var(--ink);border-color:var(--line)}
header button.ghost:hover{background:var(--surface-2)}
/* --- shell aplikasi: sidebar di kanvas + panel utama berbingkai --- */
.sidebar{display:none}
.deskbar{display:none}
@media (min-width:900px){
  header.app{display:none}
  body.app{padding-left:256px}
  .sidebar{display:flex;flex-direction:column;position:fixed;left:0;top:0;bottom:0;
    width:256px;background:var(--bg);padding:14px 12px;overflow-y:auto;z-index:5}
  .sidebar .brand{padding:4px 8px 18px}
  .sidebar nav{display:flex;flex-direction:column;gap:2px}
  .sidebar .nav-label{font-size:12px;font-weight:500;text-transform:uppercase;
    letter-spacing:.04em;color:var(--ink-2);margin:16px 10px 6px}
  .sidebar .nav-label:first-child{margin-top:0}
  .sidebar nav a{color:var(--ink);text-decoration:none;padding:0 10px;min-height:40px;
    border-radius:var(--radius-s);font-size:14px;display:flex;align-items:center;gap:12px}
  .sidebar nav a svg,.drawer nav a svg{width:18px;height:18px;flex:none}
  .sidebar nav a:hover{background:var(--surface-2)}
  .sidebar nav a[aria-current="page"]{background:var(--brand);color:var(--brand-ink);font-weight:500}
  .inset{margin:8px 8px 8px 0;background:var(--surface);border:1px solid var(--line);
    border-radius:var(--radius);min-height:calc(100vh - 16px);display:flex;flex-direction:column}
  .deskbar{display:flex;align-items:center;gap:8px;position:sticky;top:0;z-index:4;
    height:56px;padding:0 12px 0 24px;background:var(--surface);
    border-bottom:1px solid var(--line);border-radius:var(--radius) var(--radius) 0 0}
  .deskbar .page-t{font-size:14px;font-weight:500;color:var(--ink)}
  .deskbar .sp{flex:1}
  .deskbar form{margin:0}
  .deskbar button.ghost{background:var(--surface);color:var(--ink);border-color:transparent}
  .deskbar button.ghost:hover{background:var(--surface-2)}
  .deskbar .account{position:relative}
  .deskbar .account summary{display:flex;align-items:center;gap:8px;cursor:pointer;
    list-style:none;min-height:40px;padding:4px 8px 4px 4px;border-radius:var(--radius-s)}
  .deskbar .account summary::-webkit-details-marker{display:none}
  .deskbar .account summary:hover{background:var(--surface-2)}
  .deskbar .account summary svg{width:16px;height:16px;color:var(--ink-2)}
  .deskbar .avatar{width:32px;height:32px;border-radius:50%;background:var(--brand);
    color:var(--brand-ink);display:inline-flex;align-items:center;justify-content:center;
    font-weight:600;font-size:13px;flex:none}
  .deskbar .theme-toggle{width:32px;height:32px;min-height:32px;margin-top:0}
  .deskbar .vdiv{width:1px;height:20px;background:var(--line);flex:none}
  .deskbar .account .acc-name{color:var(--ink);font-size:14px;font-weight:500}
  .deskbar .account .menu{position:absolute;right:0;top:calc(100% + 6px);min-width:220px;
    background:var(--surface);border:1px solid var(--line);border-radius:12px;
    box-shadow:var(--shadow);padding:8px;z-index:7}
  .deskbar .account .menu .who{display:block;color:var(--ink-2);font-size:13px;
    padding:4px 6px 8px;border-bottom:1px solid var(--line);margin-bottom:8px}
  .deskbar .account .menu button{width:100%}
  .inset main{max-width:1280px;width:100%;margin:0 auto;padding:20px}
  .inset footer{margin:auto 0 0;max-width:none;padding:14px 24px;border-top:1px solid var(--line)}
}
main{max-width:1080px;margin:32px auto;padding:0 20px}
footer{max-width:1080px;margin:8px auto 40px;padding:0 20px;color:var(--ink-2);font-size:13px}
footer a{color:var(--ink-2)}
h2{font-size:22px;line-height:1.25;letter-spacing:-.01em;font-weight:600;margin:0 0 12px}
h3{font-size:16px;line-height:1.35;font-weight:500;margin:24px 0 10px}
.card{background:var(--surface);border:1px solid var(--line);
  border-radius:var(--radius);padding:24px;margin-bottom:16px}
.card[id]{scroll-margin-top:76px}
.card>h2:first-child,.card>h3:first-child{margin-top:0}
/* Judul kartu di aplikasi jadi kepala kartu bergaris bawah. */
body.app main .card:not(.qs-body)>h3:first-child{margin:-24px -24px 16px;padding:14px 24px;
  border-bottom:1px solid var(--line)}
.secret-row{display:flex;gap:8px;align-items:flex-start}
.secret-row input{flex:1;min-width:0}
.secret-row button{margin-top:0;flex:none}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin-bottom:16px}
.grid .card{margin-bottom:0}
.stat{font-size:24px;font-weight:600;letter-spacing:-.02em;line-height:1.2;margin:2px 0;
  font-variant-numeric:tabular-nums}
.muted{color:var(--ink-2);font-size:13px}
.stat-ico{float:right;display:inline-flex;align-items:center;justify-content:center;
  width:36px;height:36px;border-radius:var(--radius-s);border:1px solid var(--line);
  color:var(--ink);margin:0 0 6px 12px}
.stat-ico svg{width:18px;height:18px}
table{width:100%;border-collapse:collapse;font-size:14px}
th{font-weight:500;color:var(--ink);font-size:13px;text-align:left}
th,td{padding:12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:middle}
th:first-child,td:first-child{padding-left:0}
th:last-child,td:last-child{padding-right:0}
tbody tr:last-child td,table tr:last-child td{border-bottom:0}
.table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
label{display:block;font-weight:500;font-size:14px;margin:14px 0 6px}
input,textarea,select{width:100%;min-height:38px;padding:8px 12px;font:inherit;font-size:14px;
  color:var(--ink);background:var(--surface);border:1px solid var(--line);
  border-radius:var(--radius-s);margin:0 0 6px}
input[type="checkbox"],input[type="radio"]{width:auto;min-height:0;accent-color:var(--brand)}
input[type="color"]{padding:4px}
input:focus,textarea:focus,select:focus{border-color:var(--ink-2);outline:none;
  box-shadow:0 0 0 3px var(--brand-soft)}
input:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
button,.btn{background:var(--brand);color:var(--brand-ink);border:1px solid transparent;
  min-height:38px;padding:8px 16px;border-radius:var(--radius-s);cursor:pointer;
  font:inherit;font-size:14px;font-weight:500;text-decoration:none;display:inline-flex;
  align-items:center;justify-content:center;gap:6px;margin-top:10px}
button:hover,.btn:hover{background:var(--brand-2);text-decoration:none}
button.danger{background:var(--bad);color:var(--danger-ink)}
button.danger:hover{background:var(--bad-ink)}
button.ghost,.btn.ghost{background:var(--surface);color:var(--ink);border-color:var(--line)}
button.ghost:hover,.btn.ghost:hover{background:var(--surface-2)}
.btn.sm{min-height:32px;padding:4px 12px;margin-top:0;font-size:13px}
td button,td .btn{min-height:32px;padding:5px 12px;margin-top:0;font-size:13px}
button svg{width:16px;height:16px}
.badge{display:inline-flex;align-items:center;height:22px;padding:0 9px;border-radius:999px;
  font-size:12px;font-weight:500;background:var(--surface-2);color:var(--ink);white-space:nowrap}
.badge.paid,.badge.delivered,.badge.online{background:var(--ok-bg);color:var(--ok-ink)}
.badge.pending{background:var(--warn-bg);color:var(--warn-ink)}
.badge.expired,.badge.cancelled,.badge.failed,.badge.offline{background:var(--bad-bg);color:var(--bad-ink)}
.err,.ok,.warn{padding:12px 16px;border-radius:10px;margin-bottom:16px;border:1px solid}
.err{background:var(--bad-bg);color:var(--bad-ink);border-color:var(--bad-bg)}
.ok{background:var(--ok-bg);color:var(--ok-ink);border-color:var(--ok-bg)}
.warn{background:var(--warn-bg);color:var(--warn-ink);border-color:var(--warn-bg)}
code{background:var(--surface-2);padding:2px 6px;border-radius:5px;word-break:break-all;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.92em}
.qr svg{width:260px;height:260px;max-width:100%}
pre{background:#0a0a0a;color:#fafafa;padding:16px;border-radius:10px;border:1px solid var(--line);
  overflow:auto;font-size:13px;line-height:1.55}
html[data-theme="dark"] pre{background:#171717}
pre code{background:none;padding:0;color:inherit}
.docs h3{margin-top:32px}.docs table td:first-child{white-space:nowrap}
.docs p,.docs li{max-width:72ch}
ol,ul{padding-left:22px}
li{margin:4px 0}
.setlist a{display:flex;align-items:center;gap:12px;padding:14px 4px;
  border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none;
  font-weight:500;font-size:15px}
.setlist a:last-child{border-bottom:0}
.setlist a:hover{background:var(--surface-2)}
.setlist a svg{width:20px;height:20px;flex:none;color:var(--ink-2)}
.setlist .chev{margin-left:auto;color:var(--ink-2);display:flex}
.setlist .chev svg{width:18px;height:18px}
fieldset{border:1px solid var(--line);border-radius:10px;padding:10px 14px 14px;margin:14px 0 6px}
legend{font-weight:500;font-size:14px;padding:0 4px}
label.check{font-weight:400;display:block;margin:6px 0}
.filter a[aria-current="page"]{font-weight:600;color:var(--ink);background:var(--surface-2)}
.filter a{display:inline-flex;align-items:center;min-height:36px;padding:0 10px;
  border-radius:var(--radius-s);text-decoration:none;color:var(--ink-2)}
details summary{cursor:pointer;min-height:40px;display:flex;align-items:center;font-weight:500}
.btn-lg,.btn-lg-ghost{display:inline-flex;align-items:center;min-height:44px;padding:10px 20px;
  border-radius:var(--radius-s);text-decoration:none;font-weight:500}
.btn-lg{background:var(--brand);color:var(--brand-ink)}
.btn-lg:hover{background:var(--brand-2);text-decoration:none}
.btn-lg-ghost{border:1px solid var(--line);color:var(--ink);background:var(--surface)}
.btn-lg-ghost:hover{text-decoration:none;background:var(--surface-2)}
/* --- Quickstart --- */
.qs-steps{position:relative;margin:8px 0 4px}
.qs-steps::before{content:"";position:absolute;left:15px;top:10px;bottom:10px;
  width:1px;background:var(--line)}
.qs-step{display:flex;gap:14px;margin-bottom:12px;position:relative}
.qs-num{flex:none;width:32px;height:32px;border-radius:50%;background:var(--surface);
  border:1px solid var(--line);color:var(--ink);font-weight:600;font-size:13px;display:flex;
  align-items:center;justify-content:center;z-index:1;margin-top:16px}
.qs-num.done{background:var(--ok);border-color:var(--ok);color:#fff}
.qs-step.current .qs-num{background:var(--brand);border-color:var(--brand);color:var(--brand-ink)}
.qs-body{flex:1;margin:0;padding:16px 20px}
.qs-body h3{margin:0 0 4px}
.qs-body p{margin:0 0 4px}
.qs-step.current .qs-body{border-color:var(--ink)}
.qs-done{color:var(--ok-ink);font-weight:500}
.qs-next{display:inline-block;font-size:12px;font-weight:500;color:var(--ink);
  background:var(--surface-2);border-radius:999px;padding:2px 10px;margin-bottom:8px}
.qs-progress{display:flex;align-items:center;gap:12px;margin:14px 0 18px}
.qs-bar{flex:1;height:6px;border-radius:999px;background:var(--surface-2);overflow:hidden}
.qs-bar i{display:block;height:100%;background:var(--brand);border-radius:999px;
  transition:width .4s var(--ease)}
.qs-done-bar{display:flex;align-items:flex-start;gap:10px;
  background:var(--ok-bg);color:var(--ok-ink);border:1px solid var(--ok-bg);
  border-radius:12px;padding:10px 12px 10px 16px;margin-bottom:16px;font-weight:500}
.qs-done-bar.warn{background:var(--warn-bg);color:var(--warn-ink);border-color:var(--warn-bg)}
.qs-done-bar a{color:inherit;font-weight:600;text-decoration:underline}
.qs-done-bar>span{flex:1;min-width:0;padding-top:7px}
.qs-close{margin-left:auto;margin-top:0;flex:none;width:36px;height:36px;
  min-height:36px;padding:0;background:none;border:none;color:inherit;
  font-size:20px;line-height:1;border-radius:var(--radius-s)}
.qs-close:hover{background:rgba(127,127,127,.18)}
/* --- daftar tagihan --- */
.inv-card .num{text-align:right;font-variant-numeric:tabular-nums}
.card-h-actions{display:flex;gap:8px}
.filter .count{font-size:12px;color:var(--ink-2);margin-left:4px}
.pager{display:flex;justify-content:space-between;align-items:center;margin-top:12px}
.inv-card td a{overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;
  -webkit-line-clamp:2;line-clamp:2;overflow:hidden}
.inv-card .sub .badge{height:18px;padding:0 7px;font-size:11px;margin-right:6px;vertical-align:1px}
@media (min-width:721px){.inv-card td+td .sub{white-space:nowrap}}
/* Lebar sempit: tiap tagihan jadi dua kolom bertumpuk, status di baris bawah. */
@media (max-width:720px){
  .inv-card table{min-width:0}
  .inv-card table,.inv-card tbody{display:block}
  .inv-card tr:first-child{display:none}
  .inv-card tr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 16px;
    padding:14px 0;border-bottom:1px solid var(--line)}
  .inv-card tr:last-child{border-bottom:0}
  .inv-card td{display:block;padding:0;border:0}
  .inv-card td.num .sub{white-space:nowrap}
  .inv-card td:last-child{grid-column:1/-1;display:flex;align-items:center;flex-wrap:wrap;
    gap:4px 8px;margin-top:8px}
}
@media (max-width:560px){
  .inv-card .card-h{flex-wrap:wrap}
  .card-h-actions{flex-basis:100%}
}
/* --- halaman QRIS --- */
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
td .mono{font-size:13px}
.card-sub{margin:0 0 12px;max-width:72ch}
.card-h .badge{margin-left:2px}
.qris-form{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:24px}
.qr-col{display:flex;flex-direction:column}
.qr-file{position:absolute;width:1px;height:1px;min-height:0;padding:0;margin:0;
  opacity:0;overflow:hidden}
.qr-drop{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;
  gap:6px;min-height:220px;margin:0;padding:24px 20px;text-align:center;font-weight:400;
  background:var(--surface);border:1px dashed var(--line);
  border-color:color-mix(in srgb,var(--ink-2) 55%,transparent);border-radius:var(--radius);
  cursor:pointer;transition:border-color .15s var(--ease)}
.qr-drop *{pointer-events:none}
.qr-drop:hover,.qr-drop.drag{border-color:var(--ink)}
.qr-drop.drag{border-style:solid}
.qr-file:focus-visible+.qr-drop{outline:2px solid var(--focus);outline-offset:2px}
.qr-drop strong{font-size:14px;font-weight:500;color:var(--ink)}
.qr-drop .muted{max-width:30ch}
.qr-drop-ico{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;
  margin-bottom:4px;border:1px solid var(--line);border-radius:12px;color:var(--ink)}
.qr-drop-ico svg{width:20px;height:20px}
.qr-drop img{max-width:100%;max-height:140px;margin-bottom:4px;border:1px solid var(--line);
  border-radius:var(--radius-s)}
.qr-drop.has-img .qr-drop-ico{display:none}
.scan-msg{margin:10px 0 0;font-size:13px;color:var(--ink-2)}
.scan-msg:empty{display:none}
.scan-msg[data-state="ok"]{color:var(--ok-ink)}
.scan-msg[data-state="bad"]{color:var(--bad-ink)}
.hint{margin:0;font-size:13px;line-height:1.45;color:var(--ink-2)}
.qr-col .hint{margin-top:10px}
.field-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 16px}
.field-row label{margin-top:0}
.opt{margin-left:4px;font-size:12px;font-weight:400;color:var(--ink-2)}
textarea.mono{line-height:1.5;resize:vertical}
.form-actions{display:flex;justify-content:flex-end}
.form-actions button{margin:0}
@media (max-width:899px){
  .qris-form{grid-template-columns:1fr;gap:16px}
  .qr-drop{min-height:176px}
}
@media (max-width:560px){
  .field-row{grid-template-columns:1fr}
}

/* --- halaman Perangkat --- */
.pair-grid{display:grid;grid-template-columns:auto minmax(0,1fr);gap:16px 32px;align-items:center}
.pair-grid .qr{line-height:0}
.pair-info p{margin:0 0 8px;max-width:60ch}
.pair-ttl{display:inline-flex;align-items:center;gap:8px;font-size:13px;color:var(--ink-2)}
.card-f.pair-f{gap:8px;margin-top:20px}
.pair-f form{margin:0;flex:none}
.card-f.pair-f .btn,.pair-f button{width:auto;margin:0}
.dev-card strong{font-weight:500;overflow-wrap:anywhere;display:-webkit-box;
  -webkit-box-orient:vertical;-webkit-line-clamp:2;line-clamp:2;overflow:hidden}
.dev-card tr.revoked td{color:var(--ink-2)}
.dev-card td.act{text-align:right}
.dev-card td form{display:inline;margin:0}
.dev-card td button.ghost{color:var(--bad-ink)}
.dev-revoked{margin-top:12px;border-top:1px solid var(--line);padding-top:4px}
.dev-revoked summary{cursor:pointer;padding:10px 0;font-size:13px;color:var(--ink-2)}
.dev-revoked summary:hover{color:var(--ink)}
.dev-steps{margin:0}
.dev-steps li{margin:6px 0}
/* Lebar kolom tetap agar tabel HP dicabut sejajar dengan tabel utama. */
@media (min-width:721px){
  .dev-card table{table-layout:fixed}
  .dev-card th:nth-child(2){width:24%}
  .dev-card th:nth-child(3){width:18%}
  .dev-card th:nth-child(4){width:104px}
}
.pair-host code{display:inline-block;max-width:100%;overflow-wrap:anywhere;vertical-align:top}
.pair-steps{margin:4px 0 12px;padding-left:20px;font-size:13px;color:var(--ink-2)}
.pair-steps li{margin:2px 0}
/* Lebar sempit: tiap HP jadi dua baris, status dan tombol cabut di bawah. */
@media (max-width:720px){
  .dev-card table{min-width:0}
  .dev-card table,.dev-card tbody{display:block}
  .dev-card tr:first-child{display:none}
  .dev-card tr{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;
    gap:2px 16px;padding:14px 0;border-bottom:1px solid var(--line)}
  .dev-card tr:last-child{border-bottom:0}
  .dev-card td{display:block;padding:0;border:0}
  .dev-card td.last{text-align:right;white-space:nowrap}
  .dev-card td:nth-child(3),.dev-card td.act{margin-top:8px}
  .pair-grid{grid-template-columns:1fr;justify-items:center;text-align:center}
  .pair-info{width:100%}
  .pair-info p{margin-left:auto;margin-right:auto}
  .pair-actions{justify-content:center}
  .pair-bar{margin:0 auto}
  .pair-steps{display:inline-block;text-align:left}
}
@media (max-width:560px){
  .dev-card .card-h{flex-wrap:wrap}
  .card-f.pair-f{display:grid;grid-template-columns:1fr 1fr}
  .card-f.pair-f .btn,.pair-f button{width:100%}
}

/* --- keadaan kosong --- */
.empty{text-align:center;padding:28px 16px 8px}
.empty .e-ico{display:inline-flex;align-items:center;justify-content:center;
  width:48px;height:48px;border-radius:12px;border:1px solid var(--line);
  color:var(--ink);margin-bottom:10px}
.empty .e-ico svg{width:22px;height:22px}
.empty h3{margin:0 0 6px}
.empty p{color:var(--ink-2);font-size:13px;max-width:44ch;margin:0 auto 14px}
.empty .btn{margin-top:0}
/* --- dasbor --- */
.dash{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-bottom:16px}
.dash>.card{margin:0;min-width:0}
.dash>.card:not(.hello){display:flex;flex-direction:column}
.dash .span2{grid-column:span 2}
.dash .span3{grid-column:1/-1}
.card-h{display:flex;align-items:center;justify-content:space-between;gap:12px;
  margin:-24px -24px 16px;padding:12px 16px 12px 24px;min-height:57px;border-bottom:1px solid var(--line)}
.card-h h3{margin:0;display:flex;align-items:center;gap:8px}
.card-h h3 svg{width:16px;height:16px;color:var(--ink-2)}
.hello{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:28px 32px}
.hello h2{font-size:20px;font-weight:500;margin:0 0 10px}
.hello p{color:var(--ink-2);margin:0 0 18px;max-width:46ch}
.hello .btn{margin:0}
.hello svg{flex:none;width:220px;height:auto}
.hl-label{color:var(--ink-2);font-size:13px}
.hl-value{font-size:26px;font-weight:600;letter-spacing:-.02em;line-height:1.2;
  font-variant-numeric:tabular-nums}
.chg-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:4px;
  font-size:12px;color:var(--ink-2)}
.chg{display:inline-flex;align-items:center;height:20px;padding:0 8px;border-radius:999px;
  font-size:12px;font-weight:500;background:var(--surface-2);color:var(--ink)}
.chg.up{background:var(--ok-bg);color:var(--ok-ink)}
.chg.down{background:var(--bad-bg);color:var(--bad-ink)}
.ticks{display:block;width:100%;height:24px;margin:16px 0 10px}
.ticks line,.dial line{stroke:var(--ink)}
.ticks .t2,.dial .t2{opacity:.5}
.ticks .t3,.dial .t3{opacity:.2}
.ticks .t0,.dial .t0{opacity:.1}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--ink)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{width:8px;height:8px;border-radius:50%;background:var(--ink)}
.legend i.t3{opacity:.2}
.legend i.t2{opacity:.5}
.chart-svg{display:block;width:100%;height:auto}
.chart-svg .grid-l{stroke:var(--line)}
.chart-svg .bar{fill:var(--ink)}
.chart-svg .bar.zero{opacity:.15}
.chart-svg text{fill:var(--ink-2);font-size:12px;font-family:var(--font)}
.dial-box{position:relative;width:200px;max-width:100%;aspect-ratio:1;margin:4px auto 12px}
.dial{display:block;width:100%;height:100%}
.dial-c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;
  justify-content:center;text-align:center}
.dial-c b{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums}
.dial-c span{font-size:12px;color:var(--ink-2)}
.breakdown{width:100%}
.breakdown td{padding:7px 0;border:0;font-size:13px}
.breakdown td:nth-child(2),.breakdown td:nth-child(3){text-align:right;padding-left:12px;
  font-variant-numeric:tabular-nums}
.breakdown td:nth-child(3){color:var(--ink-2);width:3.5em}
.breakdown .mk{display:inline-block;width:3px;height:14px;border-radius:2px;background:var(--ink);
  margin-right:10px;vertical-align:-2px}
.breakdown .mk.t2{opacity:.5}
.breakdown .mk.t3{opacity:.2}
.stat-card{display:flex;flex-direction:column;gap:14px}
.stat-card .stat-label{font-size:14px;color:var(--ink)}
.stat-card .stat{display:inline-block;margin-right:6px}
.stat-card .badge{vertical-align:4px}
.stat-card .btn{align-self:flex-start}
.list{display:flex;flex-direction:column;margin-bottom:16px}
.list-row{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--line)}
.list-row:last-child{border-bottom:0}
.list-ico{display:inline-flex;align-items:center;justify-content:center;flex:none;
  width:36px;height:36px;border-radius:var(--radius-s);border:1px solid var(--line);color:var(--ink)}
.list-ico svg{width:16px;height:16px}
.list-main{flex:1;min-width:0}
.list-main b{display:block;font-weight:500}
.list-main span{display:block;color:var(--ink-2);font-size:13px;white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis}
.sub{display:block;color:var(--ink-2);font-size:13px}
.card-f{margin:auto -24px -24px;padding:12px 24px;border-top:1px solid var(--line)}
.card-f .btn{width:100%;margin:0}
@media (max-width:1100px){
  .dash{grid-template-columns:repeat(2,minmax(0,1fr))}
  .dash .span2{grid-column:1/-1}
}
@media (max-width:720px){
  table{min-width:520px;font-size:14px}
  .breakdown{min-width:0}
  th,td{white-space:nowrap;padding:10px 8px}
  td{white-space:normal;word-break:break-word}
  .chart{overflow-x:auto;-webkit-overflow-scrolling:touch;padding-bottom:4px}
  .chart>div{min-width:34px}
  .match-form{flex-direction:column}
  .match-form button{width:100%}
  .dash{grid-template-columns:1fr}
  .hello{padding:22px 20px}
  .hello svg{display:none}
}
.menu-btn,.bottomnav,.drawer,.backdrop{display:none}
@media (max-width:899px){
  header{padding:10px 14px;gap:6px 12px}
  header nav{display:none}
  header:not(.app) nav{display:flex;overflow-x:auto;flex-wrap:nowrap;
    -webkit-overflow-scrolling:touch;scrollbar-width:none}
  header:not(.app) nav a{white-space:nowrap}
  header .who,header .logout-form{display:none}
  header.app .theme-toggle{display:none}
  header button.ghost{min-height:44px}
  .menu-btn{display:inline-flex;align-items:center;gap:6px;min-height:44px}
  .menu-btn svg{width:20px;height:20px;flex:none}
  header .menu-btn{display:none}
  body.app{padding-bottom:84px}
  .bottomnav{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:20;
    background:var(--surface);border-top:1px solid var(--line);
    padding-bottom:env(safe-area-inset-bottom)}
  .bottomnav a,.bottomnav button{flex:1;display:flex;flex-direction:column;
    align-items:center;justify-content:center;gap:2px;min-height:58px;
    color:var(--ink-2);text-decoration:none;font-size:11px;font-weight:500;
    background:none;border:0;margin:0;padding:6px 2px;cursor:pointer;font-family:inherit}
  .bottomnav a:hover,.bottomnav button:hover{background:none;box-shadow:none}
  .bottomnav svg{width:22px;height:22px;flex:none}
  .bottomnav a[aria-current="page"]{color:var(--ink);font-weight:600}
  .backdrop{display:block;position:fixed;inset:0;background:rgba(0,0,0,.45);
    opacity:0;pointer-events:none;visibility:hidden;z-index:29;
    transition:opacity .2s,visibility 0s .2s}
  .backdrop.open{opacity:1;pointer-events:auto;visibility:visible;transition:opacity .2s}
  .drawer{display:flex;flex-direction:column;position:fixed;left:0;right:0;bottom:0;
    max-height:85vh;background:var(--surface);z-index:30;border-radius:16px 16px 0 0;
    transform:translateY(105%);visibility:hidden;overflow-y:auto;
    transition:transform .25s,visibility 0s .25s;
    padding:10px 14px calc(18px + env(safe-area-inset-bottom));box-shadow:var(--shadow)}
  .drawer::before{content:"";width:40px;height:4px;border-radius:2px;
    background:var(--line);align-self:center;margin-bottom:12px;flex:none}
  .drawer.open{transform:translateY(0);visibility:visible;transition:transform .25s}
  .drawer .brand{margin-bottom:14px}
  .drawer nav{display:flex;flex-direction:column;gap:2px}
  .drawer .nav-label{font-size:12px;font-weight:500;text-transform:uppercase;
    letter-spacing:.04em;color:var(--ink-2);margin:16px 10px 4px}
  .drawer .nav-label:first-child{margin-top:0}
  .drawer nav a{color:var(--ink);text-decoration:none;padding:12px 10px;border-radius:var(--radius-s);
    font-size:15px;min-height:48px;display:flex;align-items:center;gap:12px}
  .drawer nav a svg{width:20px;height:20px}
  .drawer nav a:hover{background:var(--surface-2)}
  .drawer nav a[aria-current="page"]{background:var(--brand);color:var(--brand-ink);font-weight:500}
  .drawer .bottom{margin-top:auto;border-top:1px solid var(--line);padding-top:14px;
    display:flex;flex-direction:column;gap:8px}
  .drawer .who{color:var(--ink-2);font-size:14px;padding:0 2px}
  .drawer .bottom button{width:100%;margin-top:0}
  .drawer .bottom .icon-btn{width:44px}
  .hero h2{font-size:28px}
  .hero{padding:32px 8px 24px}
  .account-row{display:flex;align-items:center;gap:10px;width:100%;min-height:48px;
    background:var(--surface);color:var(--ink);border:1px solid var(--line);
    border-radius:var(--radius-s);padding:10px 12px;font:inherit;font-size:15px;
    font-weight:500;cursor:pointer;text-align:left}
  .account-row svg{width:20px;height:20px;flex:none}
  .account-row .chev{margin-left:auto;color:var(--ink-2);font-size:13px}
  .logout-wrap{display:none}
  .logout-wrap.open{display:block}
  main{margin:16px auto;padding:0 14px}
  footer{padding:0 14px}
  .card{padding:18px 16px}
  .card-h,body.app main .card:not(.qs-body)>h3:first-child{margin:-18px -16px 14px;padding:12px 16px}
  .card-f{margin:14px -16px -18px;padding:12px 16px}
  h2{font-size:20px}
  .stat{font-size:22px}
  .grid{grid-template-columns:1fr}
  button,.btn,input,select{min-height:44px}
  .btn.sm,td button,td .btn{min-height:40px}
  input,textarea,select{font-size:16px}
  main form button[type="submit"]{width:100%}
  main td button[type="submit"],main td .btn{width:auto}
  .qr svg{width:min(260px,80vw);height:auto}
  pre{font-size:12.5px}
}
/* --- interaksi: halus dan singkat; dimatikan oleh prefers-reduced-motion --- */
html{scroll-behavior:smooth}
::selection{background:var(--brand);color:var(--brand-ink)}
button,.btn,header nav a,.sidebar nav a,.drawer nav a,.setlist a,
.bottomnav a,.bottomnav button,.account-row,.filter a{
  transition:background-color .15s var(--ease),color .15s var(--ease),
    border-color .15s var(--ease),transform .1s var(--ease)}
button:active,.btn:active{transform:translateY(1px)}
button:disabled,.btn:disabled{opacity:.5;cursor:not-allowed;transform:none}
input,textarea,select{transition:border-color .15s var(--ease),box-shadow .15s var(--ease)}
tbody tr td,table tr td{transition:background-color .12s var(--ease)}
@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
main .card:not(.qs-body),main .hero,main .qs-step{animation:rise .3s var(--ease) backwards}
html.norise main .card,html.norise main .hero,html.norise main .qs-step{animation:none}
@keyframes pulse-dot{0%,100%{opacity:1}50%{opacity:.35}}
.pair-bar{height:6px;border-radius:999px;background:var(--surface);border:1px solid var(--line);
  overflow:hidden;max-width:420px}
.pair-bar i{display:block;height:100%;width:100%;background:var(--ink);
  transition:width 1s linear}
@keyframes pop{0%{transform:scale(.6)}60%{transform:scale(1.15)}100%{transform:scale(1)}}
.pair-wait.done{color:var(--ok-ink);animation:pop .35s var(--ease)}
.pay-wait{display:inline-flex;align-items:center;gap:8px;font-weight:500;color:var(--ink-2)}
.pay-wait .dot{width:10px;height:10px;border-radius:50%;background:var(--warn-ink);
  animation:pulse-dot 1.8s ease-in-out infinite}
.pay-count{font-variant-numeric:tabular-nums;font-weight:600}
/* --- halaman masuk dan daftar: panel asap di kiri, formulir di kanan --- */
.auth-wrap{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(0,1fr);gap:12px;
  min-height:100vh;min-height:100dvh;padding:12px}
.auth-art{position:relative;min-height:0}
.auth-sheet{position:absolute;inset:0;border-radius:24px;background:var(--surface-2)}
.auth-sheet.s1{transform:rotate(-1.4deg)}
.auth-sheet.s2{transform:rotate(.9deg);background:var(--surface);box-shadow:var(--shadow)}
.auth-paper{position:relative;height:100%;overflow:hidden;border-radius:24px;
  border:1px solid var(--line);box-shadow:var(--shadow-lift);
  background:radial-gradient(55% 45% at 30% 38%,color-mix(in srgb,var(--ink) 12%,transparent),transparent 70%),
    radial-gradient(40% 35% at 68% 62%,var(--accent-bg),transparent 70%),var(--surface)}
.auth-paper canvas{position:absolute;inset:0;width:100%;height:100%;display:block;
  opacity:0;transition:opacity .8s var(--ease)}
.auth-paper canvas.on{opacity:1}
.auth-paper::after{content:"";position:absolute;inset:auto 0 0;height:45%;pointer-events:none;
  background:linear-gradient(to top,var(--surface) 10%,transparent)}
.auth-grain{position:absolute;inset:0;pointer-events:none;opacity:.35;mix-blend-mode:multiply;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 .6 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
html[data-theme="dark"] .auth-grain{mix-blend-mode:soft-light}
@media (prefers-color-scheme:dark){html:not([data-theme="light"]) .auth-grain{mix-blend-mode:soft-light}}
.auth-quote{position:absolute;z-index:1;left:28px;right:28px;bottom:28px;max-width:24rem}
.auth-quote p{margin:0;font-size:28px;font-weight:500;line-height:1.12;letter-spacing:-.035em;
  text-wrap:balance}
.auth-quote small{display:block;margin-top:10px;font-size:13px;line-height:1.5;color:var(--ink-2)}
main.auth-main{position:relative;display:flex;align-items:center;justify-content:center;
  max-width:none;margin:0;padding:72px 20px 56px}
.auth-form{width:100%;max-width:360px}
.auth-form h1{margin:0;font-size:34px;font-weight:600;line-height:1.05;letter-spacing:-.04em;
  text-wrap:balance}
.auth-form .lede{margin:12px 0 0;font-size:15px;color:var(--ink-2);text-wrap:pretty}
.auth-form .err{margin:24px 0 0}
.auth-form form{margin-top:28px}
.auth-form label{font-size:13px;margin:18px 0 8px}
.auth-form input{min-height:48px;margin:0;padding:0 16px;font-size:15px;border-radius:14px}
.auth-form input:focus{border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-bg)}
.auth-form .hint{margin-top:8px}
.pw-field{position:relative}
.pw-field input{padding-right:52px}
.pw-toggle{position:absolute;right:6px;top:6px;width:36px;height:36px;min-height:0;margin:0;
  padding:0;border-radius:10px;background:transparent;color:var(--ink-2)}
.pw-toggle:hover{background:var(--surface-2);color:var(--ink)}
.pw-toggle svg{width:18px;height:18px}
.pw-toggle svg+svg,.pw-toggle[aria-pressed="true"] svg{display:none}
.pw-toggle[aria-pressed="true"] svg+svg{display:block}
main.auth-main form button.auth-submit{width:100%;min-height:48px;margin-top:28px;
  border-radius:14px;font-size:15px;gap:8px}
.auth-submit svg{width:16px;height:16px;transition:transform .3s var(--ease)}
.auth-submit:hover svg{transform:translateX(2px)}
.auth-submit.busy{pointer-events:none}
.auth-submit.busy>*{display:none}
.auth-submit.busy::after{content:"";width:18px;height:18px;border-radius:50%;
  border:2px solid currentColor;border-right-color:transparent;animation:spin .7s linear infinite}
.auth-alt{margin:28px 0 0;text-align:center;font-size:13px;color:var(--ink-2)}
.auth-alt a{color:var(--ink);font-weight:500}
.auth-foot{margin:40px 0 0;text-align:center;font-size:12px;color:var(--ink-2)}
.auth-foot a{color:var(--ink-2)}
.auth-foot a:hover{color:var(--ink)}
button.auth-theme{position:absolute;right:20px;top:20px;height:36px;min-height:0;margin:0;
  padding:0 14px 0 10px;border-radius:999px;background:var(--surface);color:var(--ink);
  border-color:var(--line);font-size:13px}
button.auth-theme:hover{background:var(--surface-2)}
.auth-rise{animation:auth-rise .9s cubic-bezier(.22,1,.36,1) backwards;
  animation-delay:calc(.12s + var(--i,0) * .07s)}
@keyframes auth-rise{from{opacity:0;transform:translateY(10px);filter:blur(8px)}}
@media (max-width:899px){
  .auth-wrap{grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr}
  .auth-art{height:36vh;min-height:240px;max-height:360px}
  main.auth-main{align-items:flex-start;padding:64px 20px 40px}
  button.auth-theme{top:12px;right:12px}
}
@media (max-width:639px){
  .auth-quote{display:none}
  .auth-paper::after{display:none}
  .auth-form h1{font-size:30px}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}
  html{scroll-behavior:auto}}
"""


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def js_str(value) -> str:
    """Literal string JS yang aman disisipkan ke blok <script>.

    json.dumps mengutip dengan benar; "</" diganti "<\\/" agar nilai
    (mis. payload QRIS rakitan) tidak bisa menutup blok <script>."""
    import json as _json
    return _json.dumps(str(value)).replace("</", "<\\/")


def rp(amount) -> str:
    if amount is None:
        return "-"
    return "Rp" + f"{int(amount):,}".replace(",", ".")


_BULAN = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")


def ts(ms) -> str:
    # Nama bulan sendiri: %b ikut locale sistem dan menghasilkan bahasa Inggris.
    if not ms:
        return "-"
    d = datetime.fromtimestamp(ms / 1000, WIB)
    return f"{d.day:02d} {_BULAN[d.month - 1]} {d.year} {d:%H:%M}"


def _ts_short(ms) -> str:
    """Seperti ts(), tetapi tanpa tahun bila sama dengan tahun berjalan."""
    if not ms:
        return "-"
    d = datetime.fromtimestamp(ms / 1000, WIB)
    if d.year != datetime.now(WIB).year:
        return ts(ms)
    return f"{d.day:02d} {_BULAN[d.month - 1]} {d:%H:%M}"


def _now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def ago(ms) -> str:
    """Waktu relatif Bahasa Indonesia, mis. '5 menit lalu'."""
    if not ms:
        return ""
    diff = _now_ms() - int(ms)
    if diff < 60_000:
        return "baru saja"
    menit = diff // 60_000
    if menit < 60:
        return f"{menit} menit lalu"
    jam = menit // 60
    if jam < 24:
        return f"{jam} jam lalu"
    return f"{jam // 24} hari lalu"


# Sama dengan services.DEVICE_ONLINE_WINDOW (7 menit): HP dianggap online
# bila berkontak dengan server dalam jendela ini (heartbeat tiap ±3 menit).
DEVICE_ONLINE_WINDOW_MS = 7 * 60 * 1000


def device_state(d) -> str:
    if d["revoked"]:
        return "revoked"
    if d["last_seen_at"] and d["last_seen_at"] >= _now_ms() - DEVICE_ONLINE_WINDOW_MS:
        return "online"
    return "offline"


def device_badge(d) -> str:
    state = device_state(d)
    label = {"online": "Online", "offline": "Offline",
             "revoked": "Dicabut"}[state]
    cls = state if state in ("online", "offline") else ""
    return f"<span class='badge {cls}'>{label}</span>"


_MOON_SVG = ("<svg width='20' height='20' viewBox='0 0 24 24' fill='none' "
             "stroke='currentColor' stroke-width='2' stroke-linecap='round' "
             "stroke-linejoin='round' aria-hidden='true'>"
             "<path d='M21 12.8A9 9 0 1111.2 3 7 7 0 0021 12.8z'/></svg>")
_SUN_SVG = ("<svg width='20' height='20' viewBox='0 0 24 24' fill='none' "
            "stroke='currentColor' stroke-width='2' stroke-linecap='round' "
            "stroke-linejoin='round' aria-hidden='true'>"
            "<circle cx='12' cy='12' r='4'/>"
            "<path d='M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4"
            "M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4'/></svg>")

_THEME_SCRIPT = """<script>
(function(){try{var t=localStorage.getItem('qris-theme');
if(t==='light'||t==='dark')document.documentElement.dataset.theme=t;}catch(e){}
try{if(sessionStorage.getItem('qris-norise')){sessionStorage.removeItem('qris-norise');
document.documentElement.classList.add('norise')}}catch(e){}})();
var QRIS_MOON=""" + json.dumps(_MOON_SVG) + """;
var QRIS_SUN=""" + json.dumps(_SUN_SVG) + """;
function qrisIsDark(){var t=document.documentElement.dataset.theme;
if(t==='dark')return true;if(t==='light')return false;
return window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches;}
function qrisThemeName(){var t=document.documentElement.dataset.theme;
return t==='light'?'Terang':t==='dark'?'Gelap':'Otomatis';}
function qrisPaintTheme(){document.querySelectorAll('.theme-toggle').forEach(function(b){
b.innerHTML=qrisIsDark()?QRIS_SUN:QRIS_MOON;
b.title='Mode: '+qrisThemeName()+' — klik untuk ganti';
b.setAttribute('aria-label','Mode tampilan: '+qrisThemeName()+'. Klik untuk ganti.');});}
function qrisCycleTheme(){var order=['auto','light','dark'];
var cur=document.documentElement.dataset.theme||'auto';
var next=order[(order.indexOf(cur)+1)%3];
if(next==='auto'){delete document.documentElement.dataset.theme;}
else{document.documentElement.dataset.theme=next;}
try{localStorage.setItem('qris-theme',next);}catch(e){}
qrisPaintTheme();}
document.addEventListener('DOMContentLoaded',qrisPaintTheme);
</script>"""

_THEME_BUTTON = ("<button type='button' class='ghost theme-toggle icon-btn' "
                 "onclick='qrisCycleTheme()' aria-label='Ganti mode tampilan'>"
                 + _MOON_SVG + "</button>")

# Penutupan banner Quickstart: varian hijau ("done") diingat permanen di
# localStorage (kunci qris-qs-banner, pola sama seperti qris-theme); varian
# peringatan HP tidak aktif ("warn") hanya ditutup untuk sesi browser ini
# (sessionStorage qris-qs-warn) agar tetap tampil pada kunjungan berikutnya
# selama masalahnya belum beres.
_QS_BANNER_SCRIPT = """<script>
(function(){var b=document.getElementById('qs-banner');if(!b)return;
var warn=b.getAttribute('data-variant')==='warn';
var store=warn?window.sessionStorage:window.localStorage;
var key=warn?'qris-qs-warn':'qris-qs-banner';
try{if(store.getItem(key)==='closed'){b.style.display='none';return;}}catch(e){}
var x=b.querySelector('.qs-close');
if(x)x.addEventListener('click',function(){b.style.display='none';
try{store.setItem(key,'closed');}catch(e){}});})();
</script>"""

_FAVICON = ("<link rel='icon' href=\"data:image/svg+xml,"
            "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 19 19'%3E%3Crec"
            "t width='19' height='19' rx='4' fill='%23fff'/%3E%3Cg transform='trans"
            "late(1 1)'%3E%3Cpath fill='%230F172A' fill-rule='evenodd' d='M0 0h7v7h"
            "-7zM1 1v5h5v-5zM2 2h3v3h-3zM10 0h7v7h-7zM11 1v5h5v-5zM12 2h3v3h-3zM0 1"
            "0h7v7h-7zM1 11v5h5v-5zM2 12h3v3h-3z'/%3E%3Cpath fill='%2316A34A' fill-"
            "rule='evenodd' d='M11 11h5v5h-5zM12 12v3h3v-3zM13 13h1v1h-1z'/%3E%3C/g"
            "%3E%3C/svg%3E"
            "\">")


def _logo_svg() -> str:
    """Logo QR Klasik versi kecil: tiga penanda QR + pola penyelaras hijau."""
    return ("<svg width='30' height='30' viewBox='0 0 17 17' aria-hidden='true'>"
            "<path fill='currentColor' fill-rule='evenodd' d='M0 0h7v7h-7zM1 1v5h5v-5zM2 2h3v3h-3zM10 0h7v7h-7zM11 1v5h5v-5zM12 2h3v3h-3zM0 10h7v7h-7zM1 11v5h5v-5zM2 12h3v3h-3z'/>"
            "<path fill='#16A34A' fill-rule='evenodd' d='M11 11h5v5h-5zM12 12v3h3v-3zM13 13h1v1h-1z'/></svg>")


def _icon(path_d: str) -> str:
    return (f"<svg width='22' height='22' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
            f"stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' "
            f"aria-hidden='true'><path d='{path_d}'/></svg>")


_ICON_LIST = _icon("M6 2h9l5 5v15H6zM14 2v6h6M9 13h6M9 17h6")
_ICON_QR = _icon("M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h3v3h-3zM20 17v3h-3")
_ICON_PHONE = _icon("M7 2h10a1 1 0 011 1v18a1 1 0 01-1 1H7a1 1 0 01-1-1V3a1 1 0 011-1zM11 18h2")
_ICON_GRID = _icon("M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z")
_ICON_USER = _icon("M12 11a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 4-6 8-6s8 2 8 6")
_ICON_HOME = _icon("M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10")
_ICON_LINK = _icon("M10 14a5 5 0 007 0l3-3a5 5 0 00-7-7l-1.5 1.5M14 10a5 5 0 00-7 0l-3 3a5 5 0 007 7l1.5-1.5")
_ICON_BELL = _icon("M18 9a6 6 0 10-12 0c0 6-2 7-2 7h16s-2-1-2-7M10 20a2 2 0 004 0")
_ICON_CHART = _icon("M5 20v-6M12 20V6M19 20v-10M3 20h18")
_ICON_CODE = _icon("M8 6l-6 6 6 6M16 6l6 6-6 6")
_ICON_BOOK = _icon("M4 19.5A2.5 2.5 0 016.5 17H20V4H6.5A2.5 2.5 0 004 6.5v13zM4 19.5A2.5 2.5 0 006.5 22H20v-5")
_ICON_HELP = _icon("M12 22a10 10 0 100-20 10 10 0 000 20zM9.1 9a3 3 0 015.8 1c0 2-3 3-3 3M12 17h.01")
_ICON_KEY = _icon("M14 10a4 4 0 104 4c.5 0 1-.2 1.4-.6L21 12M14 10l7-7M17 6l3 3")
_ICON_HOOK = _icon("M6 3v6a4 4 0 004 4h8M14 9l4 4-4 4")
_ICON_LOGOUT = _icon("M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9")
_ICON_CHEV = _icon("M9 6l6 6-6 6")
_ICON_GEAR = (
    "<svg width='22' height='22' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' "
    "stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>"
    "<path d='M4 7h9M19 7h1M4 17h1M11 17h9'/>"
    "<circle cx='16' cy='7' r='2.5'/><circle cx='8' cy='17' r='2.5'/></svg>"
)
_ICON_MAIL = _icon("M4 5h16a1 1 0 011 1v12a1 1 0 01-1 1H4a1 1 0 01-1-1V6a1 1 0 011-1zM3 7l9 6 9-6")
_NAV_ICONS = {
    "/dashboard": _ICON_HOME, "/invoices": _ICON_LIST, "/links": _ICON_LINK,
    "/qris": _ICON_QR, "/devices": _ICON_PHONE, "/events": _ICON_BELL,
    "/analytics": _ICON_CHART, "/webhooks": _ICON_HOOK, "/parser": _ICON_CODE,
    "/contact-messages": _ICON_MAIL,
    "/settings": _ICON_GEAR, "/panduan/": _ICON_HELP, "/docs": _ICON_BOOK,
}
_ICON_CHECK = _icon("M22 11.1V12a10 10 0 11-5.9-9.1M22 4L12 14l-3-3")
_ICON_WALLET = _icon("M21 12V7H5a2 2 0 010-4h14v4M3 5v14a2 2 0 002 2h16v-5M18 12a2 2 0 000 4h4v-4z")
_ICON_CLOCK = _icon("M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2")


_ICON_BULB = _icon("M9 18h6M10 22h4M12 2a7 7 0 00-4 12.7c.6.5 1 1.3 1 2.1V18h6v-1.2"
                   "c0-.8.4-1.6 1-2.1A7 7 0 0012 2z")
_ICON_TREND = _icon("M3 17l6-6 4 4 8-8M14 7h7v7")
_ICON_PIE = _icon("M21 12A9 9 0 1112 3v9zM15 3.5A9 9 0 0120.5 9H15z")

# Ilustrasi kartu sapaan: meja kasir dengan papan QRIS dan HP yang menerima
# notifikasi (gaya datar, selaras ilustrasi meja Everwyn).
_COUNTER_ART = (
    "<svg viewBox='0 0 240 150' aria-hidden='true'>"
    "<rect x='20' y='112' width='200' height='7' rx='2' fill='#f97316'/>"
    "<path d='M46 119v31M194 119v31' stroke='#9a3412' stroke-width='6'/>"
    "<path d='M84 106h60l5 6H79z' fill='#52525b'/>"
    "<rect x='92' y='36' width='44' height='70' rx='5' fill='#27272a'/>"
    "<rect x='96' y='40' width='36' height='36' rx='2' fill='#fafafa'/>"
    "<path fill='#18181b' fill-rule='evenodd' d='M98 42h10v10H98zM100 44v6h6v-6zM101.5 45.5h3v3h-3z"
    "M120 42h10v10h-10zM122 44v6h6v-6zM123.5 45.5h3v3h-3zM98 64h10v10H98zM100 66v6h6v-6z"
    "M101.5 67.5h3v3h-3zM111 43h3v3h-3zM111 49h3v5h-3zM115 56h4v3h-4zM110 60h3v3h-3z"
    "M121 61h3v3h-3zM126 56h3v4h-3zM120 68h4v3h-4zM127 66h3v8h-3zM112 69h3v4h-3z'/>"
    "<rect x='101' y='84' width='26' height='4' rx='2' fill='#fafafa'/>"
    "<rect x='106' y='92' width='16' height='3' rx='1.5' fill='#71717a'/>"
    "<rect x='160' y='72' width='28' height='40' rx='5' fill='#27272a'/>"
    "<rect x='163' y='76' width='22' height='30' rx='2' fill='#fafafa'/>"
    "<rect x='150' y='52' width='48' height='16' rx='8' fill='#16a34a'/>"
    "<path d='M157 60l3 3 5-6' fill='none' stroke='#fff' stroke-width='2' "
    "stroke-linecap='round' stroke-linejoin='round'/>"
    "<rect x='169' y='57' width='22' height='3' rx='1.5' fill='#dcfce7'/>"
    "<rect x='169' y='62' width='14' height='2.5' rx='1.25' fill='#bbf7d0'/>"
    "<path d='M32 94h20l-3 18H35z' fill='#a1a1aa'/>"
    "<path d='M42 94V66M42 84c-12 0-16-8-16-16 10 0 16 6 16 16zm0-8c0-12 6-18 16-18 "
    "0 12-6 18-16 18z' fill='#14b8a6' stroke='#0f766e' stroke-width='1.5'/></svg>"
)


def _wrap_tables(html: str) -> str:
    """Bungkus tiap <table> polos sampai </table> pertama sesudahnya dengan
    div.table-wrap. Sama dengan re.sub(r"<table>(.*?)</table>", ...) tetapi
    linear: regex malas itu kuadratik pada banyak <table> tanpa penutup."""
    out, i = [], 0
    while (s := html.find("<table>", i)) != -1 and (e := html.find("</table>", s + 7)) != -1:
        out += [html[i:s], "<div class='table-wrap'>", html[s:e + 8], "</div>"]
        i = e + 8
    out.append(html[i:])
    return "".join(out)

def _greeting(now=None) -> str:
    """Sapaan menurut jam WIB."""
    h = (now or datetime.now(WIB)).hour
    if 4 <= h < 11:
        return "Selamat pagi"
    if 11 <= h < 15:
        return "Selamat siang"
    if 15 <= h < 18:
        return "Selamat sore"
    return "Selamat malam"


def _rp_short(v) -> str:
    """Label sumbu ringkas: 12 jt, 2,5 jt, 750 rb."""
    v = float(v)
    if v >= 1_000_000:
        s, unit = v / 1_000_000, " jt"
    elif v >= 1_000:
        s, unit = v / 1_000, " rb"
    else:
        return str(int(v))
    return f"{s:.1f}".rstrip("0").rstrip(".").replace(".", ",") + unit


def _nice_step(raw: float) -> float:
    """Langkah sumbu yang enak dibaca (1, 2, 2,5, 5 x 10^n) >= raw."""
    import math
    if raw <= 0:
        return 25_000
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def _revenue_chart(daily: list, w: int = 720) -> str:
    """Grafik batang SVG pendapatan harian + tabel untuk pembaca layar."""
    h, left, right, top_pad, bottom = 240, 52, 6, 10, 26
    pw, ph = w - left - right, h - top_pad - bottom
    top = _nice_step(max([d[1] for d in daily] + [0]) / 4) * 4
    svg = ""
    for k in range(5):
        y = top_pad + ph - ph * k / 4
        svg += (f"<line class='grid-l' x1='{left}' x2='{w - right}' y1='{y:.1f}' y2='{y:.1f}'/>"
                f"<text x='{left - 8}' y='{y + 4:.1f}' text-anchor='end'>"
                f"{_rp_short(top * k / 4)}</text>")
    band = pw / max(len(daily), 1)
    for i, (label, total, _count) in enumerate(daily):
        bh = max(ph * total / top, 2)
        cls = "bar" if total else "bar zero"
        svg += (f"<rect class='{cls}' x='{left + i * band + band * .22:.1f}' "
                f"y='{top_pad + ph - bh:.1f}' width='{band * .56:.1f}' height='{bh:.1f}' rx='2'/>"
                f"<text x='{left + i * band + band / 2:.1f}' y='{h - 8}' "
                f"text-anchor='middle'>{esc(label)}</text>")
    best = max(daily, key=lambda d: d[1]) if daily else ("-", 0, 0)
    label = (f"Grafik batang pendapatan harian {len(daily)} hari terakhir. "
             f"Hari tertinggi: {best[0]} sebesar {rp(best[1])} dari {best[2]} transaksi.")
    rows = "".join(f"<tr><td>{esc(d[0])}</td><td>{rp(d[1])}</td><td>{d[2]}</td></tr>"
                   for d in daily)
    return (f"<svg class='chart-svg' viewBox='0 0 {w} {h}' role='img' "
            f"aria-label='{esc(label)}'>{svg}</svg>"
            # tabel mengabaikan width:1px, jadi sr-only dipasang di div pembungkus.
            f"<div class='sr-only'><table><caption>Pendapatan harian {len(daily)} hari "
            f"terakhir</caption><tr><th scope=\"col\">Tanggal</th>"
            f"<th scope=\"col\">Pendapatan</th><th scope=\"col\">Transaksi</th>"
            f"</tr>{rows}</table></div>")


def _tick_bar(ratio: float, ticks: int = 60) -> str:
    """Bilah garis tipis: bagian terisi pekat, sisanya pudar."""
    filled = round(max(0.0, min(1.0, ratio)) * ticks)
    lines = "".join(
        f"<line x1='{i * 5 + 2.5}' x2='{i * 5 + 2.5}' y1='0' y2='20' stroke-width='2.5' "
        f"class='{'t1' if i < filled else 't3'}'/>" for i in range(ticks))
    return (f"<svg class='ticks' viewBox='0 0 {ticks * 5} 20' preserveAspectRatio='none' "
            f"aria-hidden='true'>{lines}</svg>")


def _tick_dial(shares: list, ticks: int = 60) -> str:
    """Cincin garis: tiap segmen (pekat, sedang, pudar) sebanding porsinya."""
    total = sum(shares)
    tones = ("t1", "t2", "t3")

    def tone(pos: float) -> str:
        if not total:
            return "t0"
        acc = 0.0
        for k, share in enumerate(shares):
            acc += share / total
            if pos < acc:
                return tones[min(k, 2)]
        return tones[min(len(shares) - 1, 2)]

    lines = "".join(
        f"<line x1='100' x2='100' y1='4' y2='18' stroke-width='3' stroke-linecap='round' "
        f"transform='rotate({i * 360 / ticks:g} 100 100)' class='{tone((i + .5) / ticks)}'/>"
        for i in range(ticks))
    return f"<svg class='dial' viewBox='0 0 200 200' aria-hidden='true'>{lines}</svg>"


def _change(cur, prev, note: str) -> str:
    """Chip persen perubahan; kosong bila tidak ada pembanding."""
    if not prev:
        return ""
    pct = round((cur - prev) * 100 / prev)
    tone = "up" if pct > 0 else "down" if pct < 0 else ""
    return (f"<div class='chg-row'><span class='chg {tone}'>{'+' if pct > 0 else ''}"
            f"{pct}%</span>{note}</div>")


def _empty_state(icon: str, title: str, desc: str, href: str = "",
                 cta: str = "") -> str:
    """Keadaan kosong berilustrasi ikon + ajakan bertindak."""
    btn = f"<a class='btn' href='{href}'>{cta}</a>" if href and cta else ""
    return (f"<div class='empty'><span class='e-ico'>{icon}</span>"
            f"<h3>{title}</h3><p>{desc}</p>{btn}</div>")


def _page_href(base: str, params: str, p: int) -> str:
    """Tautan ke halaman p. `params` = query lain tanpa page, sudah aman HTML
    (pemisah &amp;); halaman 1 tidak memakai ?page=."""
    q = params + (("&amp;" if params else "") + f"page={p}" if p > 1 else "")
    return base + ("?" + q if q else "")


def _pager(base: str, params: str, page: int, has_next: bool, label: str) -> str:
    """Navigasi Sebelumnya/Berikutnya; kosong bila semua muat satu halaman."""
    if not (page > 1 or has_next):
        return ""
    return (f"<nav class=\"pager\" aria-label=\"{label}\"><span>Halaman {page}</span><span>"
            + (f"<a class='btn ghost sm' href='{_page_href(base, params, page - 1)}'>Sebelumnya</a> "
               if page > 1 else "")
            + (f"<a class='btn ghost sm' href='{_page_href(base, params, page + 1)}'>Berikutnya</a>"
               if has_next else "")
            + "</span></nav>")


def _empty_page(icon: str, what: str, base: str, params: str = "") -> str:
    """Halaman di luar jangkauan (mis. ?page=99): arahkan kembali ke halaman 1."""
    return _empty_state(icon, "Halaman ini kosong",
                        f"Tidak ada {what} lagi di halaman ini.",
                        _page_href(base, params, 1), "Kembali ke halaman 1")

_DRAWER_JS = (
    "<script>var qrisDrawerTrigger=null;"
    "function qrisDrawerFocusables(d){"
    "var list=d.querySelectorAll("
    "'a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex=\"-1\"])');"
    "return Array.prototype.filter.call(list,function(el){"
    "return el.getClientRects().length>0})}"
    "function qrisSetInert(on){"
    "document.querySelectorAll('header.app,main,.bottomnav,.sidebar')"
    ".forEach(function(el){if('inert' in el)el.inert=on;"
    "if(on){el.setAttribute('aria-hidden','true')}"
    "else{el.removeAttribute('aria-hidden')}})}"
    "function qrisToggleDrawer(){"
    "var d=document.getElementById('drawer'),b=document.getElementById('backdrop');"
    "var open=d.classList.toggle('open');b.classList.toggle('open',open);"
    "document.querySelectorAll('.menu-btn').forEach(function(x){"
    "x.setAttribute('aria-expanded',open?'true':'false')});"
    "qrisSetInert(open);"
    "if(open){qrisDrawerTrigger=document.activeElement;"
    "var first=d.querySelector('nav a');"
    "var f=qrisDrawerFocusables(d);"
    "if(first)first.focus();else if(f.length)f[0].focus();}"
    "else if(qrisDrawerTrigger&&qrisDrawerTrigger.focus){qrisDrawerTrigger.focus();}}"
    "function qrisToggleLogout(){var w=document.getElementById('logout-wrap');"
    "var b=document.getElementById('account-row');var open=w.classList.toggle('open');"
    "b.setAttribute('aria-expanded',open?'true':'false')}"
    "function qrisCopy(t,b){"
    "function ok(){var o=b.textContent;b.textContent='Tersalin ✓';"
    "setTimeout(function(){b.textContent=o},1500)}"
    "function fail(){var o=b.textContent;"
    "b.textContent='Gagal menyalin — salin manual';"
    "setTimeout(function(){b.textContent=o},2500);"
    "var els=document.querySelectorAll('.pair-code,code,input');"
    "for(var i=0;i<els.length;i++){var e=els[i];"
    "if(e.textContent===t||e.value===t){"
    "if(e.select){e.select()}else{try{var r=document.createRange();"
    "r.selectNodeContents(e);var s=getSelection();s.removeAllRanges();"
    "s.addRange(r)}catch(x){}}break}}}"
    "function fallback(){try{var ta=document.createElement('textarea');"
    "ta.value=t;ta.setAttribute('readonly','');"
    "ta.style.position='fixed';ta.style.opacity='0';"
    "document.body.appendChild(ta);ta.select();"
    "var done=document.execCommand('copy');document.body.removeChild(ta);"
    "if(done){ok()}else{fail()}}catch(e){fail()}}"
    "if(navigator.clipboard&&navigator.clipboard.writeText&&window.isSecureContext){"
    "navigator.clipboard.writeText(t).then(ok).catch(fallback)}else{fallback()}}"
    "document.addEventListener('keydown',function(e){"
    "var d=document.getElementById('drawer');"
    "if(!d||!d.classList.contains('open'))return;"
    "if(e.key==='Escape'){qrisToggleDrawer();return}"
    "if(e.key==='Tab'){var f=qrisDrawerFocusables(d);if(!f.length)return;"
    "var first=f[0],last=f[f.length-1];"
    "if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}"
    "else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}});"
    "</script>"
)


def _is_operator(session) -> bool:
    """True bila sesi milik merchant pertama (operator instance).

    Sesi uji berbentuk dict polos tanpa kolom is_operator: perlakukan
    sebagai bukan operator (menu operator disembunyikan)."""
    try:
        return bool(session["is_operator"])
    except Exception:
        return False


def layout(title: str, session, content: str, allow_register: bool = True,
           description: str = "") -> str:
    brand_href = "/dashboard" if session else "/"
    brand = (f"<a class='brand' href='{brand_href}' aria-label='QRISTrack, ke beranda'>"
             f"<span class='logo-tile'>{_logo_svg()}</span><span class='brand-t'>"
             f"<b>QRISTrack</b><small>Pelacak pembayaran QRIS</small></span></a>")
    sidebar = ""
    deskbar = ""
    drawer = ""
    bottomnav = ""
    body_class = ""
    if session:
        _kontak = ('<a href="/contact-messages">Pesan Kontak</a>'
                   if _is_operator(session) else "")
        links = (
            '<a href="/dashboard">Dasbor</a><a href="/invoices">Tagihan</a>'
            '<a href="/links">Link Bayar</a><a href="/qris">QRIS</a>'
            '<a href="/devices">Perangkat</a><a href="/events">Notifikasi</a>'
            '<a href="/analytics">Analitik</a><a href="/webhooks">Log Webhook</a>'
            '<a href="/parser">Parser</a>' + _kontak +
            '<a href="/settings">Pengaturan</a>'
            '<a href="/panduan/">Panduan</a>'
            '<a href="/docs">Dokumentasi API</a>'
        )
        who = f'<span class="who">{esc(session["merchant_name"])}</span>'
        logout = ('<form method="post" action="/logout">'
                  f'{csrf_input(session)}'
                  '<button class="ghost" type="submit">Keluar</button></form>')
        nav = (
            f'<nav aria-label="Utama">{links}</nav>'
            f'<span class="sp"></span>{who}' + _THEME_BUTTON +
            '<form method="post" action="/logout" class="logout-form">'
            f'{csrf_input(session)}'
            '<button class="ghost" type="submit">Keluar</button></form>'
        )
        def _nav_link(href: str, label: str) -> str:
            return f'<a href="{href}">{_NAV_ICONS.get(href, "")}{label}</a>'

        grouped = (
            "<div class='nav-label'>Utama</div>"
            + _nav_link("/dashboard", "Dasbor") + _nav_link("/invoices", "Tagihan")
            + _nav_link("/links", "Link Bayar")
            + "<div class='nav-label'>Operasional</div>"
            + _nav_link("/qris", "QRIS") + _nav_link("/devices", "Perangkat")
            + _nav_link("/events", "Notifikasi")
            + "<div class='nav-label'>Pantau</div>"
            + _nav_link("/analytics", "Analitik") + _nav_link("/webhooks", "Log Webhook")
            + _nav_link("/parser", "Parser")
            + (_nav_link("/contact-messages", "Pesan Kontak")
               if _is_operator(session) else "")
            + "<div class='nav-label'>Akun</div>"
            + _nav_link("/settings", "Pengaturan") + _nav_link("/panduan/", "Panduan")
            + _nav_link("/docs", "Dokumentasi API")
        )
        sidebar = (
            f"<aside class='sidebar'>{brand}"
            f"<nav aria-label='Utama'>{grouped}</nav></aside>"
        )
        _initial = esc((session["merchant_name"] or "?")[:1].upper())
        deskbar = (
            f"<header class='deskbar'><span class='page-t'>{esc(title)}</span>"
            f"<span class='sp'></span>"
            f"{_THEME_BUTTON}<span class='vdiv' aria-hidden='true'></span>"
            f"<details class='account'><summary>"
            f"<span class='avatar' aria-hidden='true'>{_initial}</span>"
            f"<span class='acc-name'>{esc(session['merchant_name'])}</span>"
            f"{_ICON_CHEV}</summary>"
            f"<div class='menu'>{who}{logout}</div></details></header>"
        )
        account_row = (
            "<button type='button' class='account-row' id='account-row' "
            "onclick='qrisToggleLogout()' aria-expanded='false' "
            f"aria-label='Akun {esc(session['merchant_name'])}'>{_ICON_USER}"
            f"<span>{esc(session['merchant_name'])}</span>"
            f"<span class='chev'>{_ICON_CHEV}</span></button>"
            f"<div class='logout-wrap' id='logout-wrap'>{logout}</div>"
        )
        drawer = (
            "<div class='backdrop' id='backdrop' onclick='qrisToggleDrawer()'></div>"
            f"<aside class='drawer' id='drawer' role='dialog' aria-modal='true' "
            f"aria-label='Menu'>{brand}"
            f"<nav aria-label='Utama'>{grouped}</nav>"
            f"<div class='bottom'>{account_row}{_THEME_BUTTON}</div></aside>"
        )
        bottomnav = (
            "<nav class='bottomnav' aria-label='Navigasi bawah'>"
            f"<a href='/dashboard'>{_ICON_HOME}Dasbor</a>"
            f"<a href='/invoices'>{_ICON_LIST}Tagihan</a>"
            f"<a href='/qris'>{_ICON_QR}QRIS</a>"
            f"<a href='/devices'>{_ICON_PHONE}Perangkat</a>"
            "<button type='button' class='menu-btn' onclick='qrisToggleDrawer()' "
            f"aria-label='Buka semua menu' aria-expanded='false'>{_ICON_GRID}Menu</button>"
            "</nav>"
        )
        body_class = " class='app'"
        header_class = " class='app'"
    else:
        # Tautan Daftar hanya bila pendaftaran dibuka — sama seperti CTA
        # hero dan halaman login; kalau tidak, pengunjung mendarat di 403.
        daftar_link = ('<a href="/register" class="btn-link">Daftar</a>'
                       if allow_register else "")
        nav = ('<nav aria-label="Publik"><a href="/#fitur">Fitur</a>'
               '<a href="/#cara-kerja">Cara Kerja</a>'
               '<a href="/contact">Kontak</a>'
               '<a href="/login">Masuk</a>'
               + daftar_link + '</nav>'
               '<span class="sp"></span>' + _THEME_BUTTON)
        header_class = ""
    active_js = (
        # Tab di dalam <main> (mis. filter tagihan) menandai dirinya dari server;
        # path-nya sama untuk semua tab, jadi jangan ikut ditandai di sini.
        "<script>document.querySelectorAll('nav a').forEach(function(a){"
        "if(a.closest('main'))return;"
        "if(location.pathname===a.getAttribute('href')||"
        "location.pathname.startsWith(a.getAttribute('href')+'/'))"
        "a.setAttribute('aria-current','page')});</script>"
        + _DRAWER_JS
    ) if session else ""
    # Tabel digeser di wadahnya sendiri agar teks kartu tidak ikut bergeser.
    # Hanya <table> polos yang dibungkus, berpasangan dengan penutupnya:
    # tabel ber-class (grafik, rincian) tidak boleh menyisakan </div> liar.
    content = _wrap_tables(content)
    # Meta description + OpenGraph hanya untuk halaman publik yang
    # menyediakan deskripsi (landing/kontak/login/register): pratinjau
    # tautan dan hasil pencarian tidak lagi polos.
    meta = ""
    if description:
        meta = (f"<meta name='description' content='{esc(description)}'>"
                f"<meta property='og:title' content='{esc(title)} — QRISTrack'>"
                f"<meta property='og:description' content='{esc(description)}'>"
                f"<meta property='og:type' content='website'>")
    return (
        f"<!doctype html><html lang='id'><head><meta charset='utf-8'>"
        f"<meta name='viewport' content='width=device-width,initial-scale=1'>{_FAVICON}"
        f"<title>{esc(title)} — QRISTrack</title>{meta}{_THEME_SCRIPT}<style>{CSS}</style></head>"
        f"<body{body_class}><a class='skip' href='#konten'>Lewati ke konten</a>"
        f"{sidebar}{drawer}" + ("<div class='inset'>" if session else "") + f"{deskbar}"
        f"<header{header_class}>{brand}{nav}</header>"
        f"<main id='konten'><h1 class='sr-only'>{esc(title)}</h1>{content}</main>"
        f"<footer>QRISTrack — open-source, self-hosted. · "
        f"<a href='/panduan/'>Panduan</a> · "
        f"<a href='/api/docs'>Dokumentasi API</a> · "
        f"<a href='https://github.com/budimanw1/qris-listener'>GitHub</a> · "
        f"<a href='/contact'>Kontak</a></footer>"
        + ("</div>" if session else "") + f"{bottomnav}{active_js}</body></html>"
    )


def flash(error: str = "", ok: str = "") -> str:
    out = ""
    if error:
        out += f"<div class='err' role='alert'>{esc(error)}</div>"
    if ok:
        out += f"<div class='ok' role='status'>{esc(ok)}</div>"
    return out


def csrf_input(session) -> str:
    return f"<input type='hidden' name='csrf' value='{esc(session['csrf'])}'>"


def landing_page(allow_register: bool = True) -> str:
    daftar = ('<a class="btn-lg" href="/register">Daftar gratis</a>'
              if allow_register else "")
    return layout("Deteksi Pembayaran QRIS Otomatis", None, f"""
<div class="hero">
<h2>Pembayaran QRIS terdeteksi otomatis,<br>tanpa cek manual satu-satu</h2>
<p>QRISTrack membaca notifikasi pembayaran dari HP toko Anda dan
mencocokkannya ke tagihan secara otomatis — saldo top-up, pesanan, dan
invoice lunas tercatat sendiri, lengkap dengan webhook ke sistem Anda.
Cukup pakai HP Android lama yang sudah tidak terpakai sebagai listener
24 jam di toko. Open-source dan bisa di-self-host.</p>
<div class="cta">{daftar}
<a class="btn-lg-ghost" href="/login">Masuk</a></div>
<div class="chips"><span class="chip">Open-source (MIT)</span>
<span class="chip">Self-hosted dengan Docker</span>
<span class="chip">Tanpa biaya per transaksi</span>
<span class="chip">API v2 + webhook</span></div>
</div>
<h3 class="section-t" id="fitur">Fitur utama</h3>
<div class="feat">
<div class="card"><span class="f-ico">{_ICON_BELL}</span><h3>Deteksi otomatis</h3>
<p class="muted">HP Android di toko membaca notifikasi "pembayaran
diterima" dari aplikasi merchant (GoPay Merchant, DANA, ShopeePay
Merchant, m-banking, dll.) dan server mencocokkan nominal + kode unik
ke tagihan yang tepat.</p></div>
<div class="card"><span class="f-ico">{_ICON_CODE}</span><h3>API &amp; webhook modern</h3>
<p class="muted">REST API v2 berstandar OpenAPI 3.1, error RFC 9457,
idempotency, dan webhook Standard Webhooks — siap disambungkan ke panel
SMM, toko online, atau sistem Anda sendiri.</p></div>
<div class="card"><span class="f-ico">{_ICON_HOME}</span><h3>Self-hosted &amp; open-source</h3>
<p class="muted">Jalankan di server Anda sendiri dengan Docker. Tanpa
biaya per transaksi, tanpa vendor lock-in, data pembayaran tetap milik
Anda.</p></div>
<div class="card"><span class="f-ico">{_ICON_GEAR}</span><h3>Parser fleksibel</h3>
<p class="muted">Format notifikasi berubah? Sesuaikan pola bacanya dari
dashboard tanpa perlu memperbarui aplikasi HP.</p></div>
<div class="card"><span class="f-ico">{_ICON_LINK}</span><h3>Link bayar &amp; halaman bayar</h3>
<p class="muted">Buat link bayar publik dan halaman bayar ber-branding
toko Anda; pembeli membayar, sistem Anda langsung tahu.</p></div>
<div class="card"><span class="f-ico">{_ICON_CHART}</span><h3>Pantau &amp; analitik</h3>
<p class="muted">Status HP listener diperbarui otomatis, riwayat notifikasi, log
webhook berdiagnosis, dan grafik pendapatan 14 hari.</p></div>
</div>
<h3 class="section-t" id="cara-kerja">Cara kerja</h3>
<div class="steps-grid">
<div class="card"><span class="num">1</span><h3>Pasang QRIS Anda</h3>
<p class="muted">Unggah screenshot QRIS statis toko — payload terbaca
otomatis di browser Anda.</p></div>
<div class="card"><span class="num">2</span><h3>Hubungkan HP toko</h3>
<p class="muted">Pasang aplikasi QRISTrack, pindai kode pairing,
izinkan baca notifikasi. Selesai dalam semenit.</p></div>
<div class="card"><span class="num">3</span><h3>Terima pembayaran</h3>
<p class="muted">Buat tagihan dari dashboard/API; saat pembeli membayar,
tagihan lunas otomatis dan webhook terkirim ke sistem Anda.</p></div>
</div>
<div class="hero">
<h3>Mulai sekarang</h3>
<p>Gratis dan open-source. Untuk pertanyaan atau bantuan, kunjungi
<a href="/contact">halaman kontak</a>.</p>
<div class="cta">{daftar}</div>
</div>""", allow_register=allow_register,
        description="QRISTrack mendeteksi pembayaran QRIS otomatis dari "
                    "notifikasi HP Android toko — tanpa biaya per transaksi, "
                    "open-source, dan bisa di-self-host dengan Docker.")


def contact_page(ok: str = "", error: str = "", name: str = "",
                 email: str = "", message: str = "",
                 allow_register: bool = True) -> str:
    return layout("Kontak", None, f"""
<div class="card" style="max-width:560px;margin:40px auto">
<h2>Hubungi kami</h2>{flash(error, ok)}
<p class="muted">Punya pertanyaan tentang QRISTrack, butuh bantuan
setup, atau mau melaporkan masalah? Kirim pesan lewat formulir ini —
kami balas ke email Anda.</p>
<form method="post" action="/contact">
<label for="c-name">Nama</label>
<input id="c-name" name="name" required maxlength="100" autocomplete="name" value="{esc(name)}">
<label for="c-email">Email</label>
<input id="c-email" name="email" type="email" required maxlength="150"
autocomplete="email" value="{esc(email)}">
<label for="c-msg">Pesan</label>
<textarea id="c-msg" name="message" rows="5" required maxlength="2000">{esc(message)}</textarea>
<button type="submit">Kirim pesan</button>
</form>
<p class="muted">Untuk urusan teknis, sertakan versi aplikasi dan
langkah yang sudah Anda coba agar kami bisa membantu lebih cepat.</p>
<p class="muted">Formulir bermasalah? Untuk pertanyaan teknis, lihat
<a href="/api/docs">Dokumentasi API</a>, atau hubungi pengelola server
ini melalui kanal yang sudah Anda kenal.</p>
</div>""", allow_register=allow_register,
        description="Hubungi pengelola QRISTrack untuk pertanyaan, "
                    "bantuan setup, atau laporan masalah.")


_ICON_EYE = _icon("M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z")
_ICON_EYE_OFF = _icon("M3 3l18 18M10.6 10.6a3 3 0 004.2 4.2M9.9 5.2A10 10 0 0112 5c6.4 0 10 7 10 7"
                      "a17 17 0 01-3.2 4.2M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7a10 10 0 005.4-1.6")
_ICON_ARROW = _icon("M5 12h14M13 6l6 6-6 6")

# Asap: noise fBm yang dibengkokkan dua kali (domain warping), diaduk penunjuk.
# Terang: tinta di atas kertas; gelap: asap pucat. Urat hijau mengikuti tepi asap.
_SMOKE_FS = """#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform vec2 R;uniform float T;uniform vec2 M;uniform float D;
float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float v=0.,a=.5;mat2 m=mat2(1.6,1.2,-1.2,1.6);
for(int i=0;i<5;i++){v+=a*n(p);p=m*p+vec2(1.7,9.2);a*=.5;}return v;}
void main(){vec2 uv=gl_FragCoord.xy/R;float ar=R.x/R.y;
vec2 p=vec2(uv.x*ar,uv.y)*1.3;float t=T*.06;
vec2 d=p-vec2(M.x*ar,M.y)*1.3;p+=vec2(-d.y,d.x)*exp(-dot(d,d)*1.8)*.5;
vec2 q=vec2(fbm(p+vec2(0.,t)),fbm(p+vec2(5.2,1.3)-t*.8));
vec2 r=vec2(fbm(p+3.*q+vec2(1.7,9.2)+t*1.1),fbm(p+3.*q+vec2(8.3,2.8)-t));
float f=fbm(p+2.5*r+vec2(t*.4,-t*.3));
float s=smoothstep(.3,.86,f);s*=s;
float rim=smoothstep(.55,.75,f)*(1.-smoothstep(.75,.95,f));
float vein=(1.-smoothstep(0.,.035,abs(f-.6)))*smoothstep(.45,.65,r.y);
vec3 lit=mix(vec3(1.),vec3(.04),s*.82);lit=mix(lit,vec3(.086,.639,.29),vein*.75);
vec3 drk=vec3(.039)+vec3(.8,.81,.79)*s*.6+vec3(.9)*rim*.07+vec3(.29,.87,.5)*vein*.8;
vec3 c=mix(lit,drk,D)+(h(gl_FragCoord.xy+fract(t))-.5)/255.;
gl_FragColor=vec4(c,1.);}"""

_AUTH_JS = """<script>
function qrisTogglePw(b){var i=document.getElementById(b.getAttribute('aria-controls'));
var on=i.type==='password';i.type=on?'text':'password';b.setAttribute('aria-pressed',on);
b.setAttribute('aria-label',on?'Sembunyikan password':'Tampilkan password');}
function qrisPaintAuthTheme(){var b=document.getElementById('auth-theme');if(!b)return;
b.innerHTML=(qrisIsDark()?QRIS_MOON:QRIS_SUN)+'<span>'+qrisThemeName()+'</span>';
b.setAttribute('aria-label','Mode tampilan: '+qrisThemeName()+'. Klik untuk ganti.');}
qrisPaintAuthTheme();
(function(){var f=document.querySelector('.auth-form form');if(!f)return;
var b=f.querySelector('.auth-submit');
f.addEventListener('submit',function(e){if(b.classList.contains('busy')){e.preventDefault();return;}
b.classList.add('busy');b.setAttribute('aria-busy','true');});
window.addEventListener('pageshow',function(){b.classList.remove('busy');b.removeAttribute('aria-busy');});})();
(function(){var c=document.getElementById('smoke');if(!c||!window.WebGLRenderingContext)return;
var gl=c.getContext('webgl',{antialias:false,alpha:false,depth:false,powerPreference:'low-power'});
if(!gl)return;
function sh(k,s){var o=gl.createShader(k);gl.shaderSource(o,s);gl.compileShader(o);return o;}
var pr=gl.createProgram();
gl.attachShader(pr,sh(gl.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'));
gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,""" + json.dumps(_SMOKE_FS) + """));
gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return;
gl.useProgram(pr);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
var al=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(al);
gl.vertexAttribPointer(al,2,gl.FLOAT,false,0,0);
var uR=gl.getUniformLocation(pr,'R'),uT=gl.getUniformLocation(pr,'T'),
uM=gl.getUniformLocation(pr,'M'),uD=gl.getUniformLocation(pr,'D');
var rm=window.matchMedia('(prefers-reduced-motion: reduce)');
var m={x:.7,y:.4,tx:.7,ty:.4},dark=qrisIsDark()?1:0,shade=dark,t0=performance.now(),last=0,raf=0;
function now(){return 40+(performance.now()-t0)/1000;}
function draw(t){gl.uniform2f(uR,c.width,c.height);gl.uniform1f(uT,t);
gl.uniform2f(uM,m.x,m.y);gl.uniform1f(uD,shade);gl.drawArrays(gl.TRIANGLES,0,3);}
function frame(ts){raf=requestAnimationFrame(frame);if(ts-last<31)return;
var dt=Math.min((ts-last)/1000,.1);last=ts;var k=Math.min(1,dt*2.2);
m.x+=(m.tx-m.x)*k;m.y+=(m.ty-m.y)*k;shade+=(dark-shade)*Math.min(1,dt*3.5);draw(now());}
function play(){cancelAnimationFrame(raf);raf=0;
if(rm.matches||document.hidden){shade=dark;draw(40);}else{raf=requestAnimationFrame(frame);}}
function fit(){var s=Math.min(window.devicePixelRatio||1,2)*.4;
c.width=Math.max(1,Math.round(c.clientWidth*s));c.height=Math.max(1,Math.round(c.clientHeight*s));
gl.viewport(0,0,c.width,c.height);draw(rm.matches?40:now());}
if(window.ResizeObserver)new ResizeObserver(fit).observe(c);else window.addEventListener('resize',fit);
fit();c.classList.add('on');
c.parentNode.addEventListener('pointermove',function(e){var b=c.getBoundingClientRect();
m.tx=(e.clientX-b.left)/b.width;m.ty=1-(e.clientY-b.top)/b.height;});
function retheme(){dark=qrisIsDark()?1:0;if(!raf){shade=dark;draw(40);}}
new MutationObserver(retheme).observe(document.documentElement,
{attributes:true,attributeFilter:['data-theme']});
var cs=window.matchMedia('(prefers-color-scheme: dark)');
if(cs.addEventListener){cs.addEventListener('change',retheme);rm.addEventListener('change',play);}
document.addEventListener('visibilitychange',play);play();})();
</script>"""


def _pw_field(fid: str, autocomplete: str, extra: str = "") -> str:
    return (f'<div class="pw-field"><input id="{fid}" name="password" type="password" '
            f'required{extra} autocomplete="{autocomplete}">'
            f"<button type='button' class='pw-toggle' aria-controls='{fid}' aria-pressed='false' "
            f"aria-label='Tampilkan password' onclick='qrisTogglePw(this)'>"
            f"{_ICON_EYE}{_ICON_EYE_OFF}</button></div>")


def _auth_page(title: str, heading: str, lede: str, body: str, description: str) -> str:
    """Halaman masuk/daftar: panel asap WebGL di kiri, formulir di kanan.
    Tanpa header dan footer dasbor; tema tetap memakai qris-theme."""
    return (
        f"<!doctype html><html lang='id'><head><meta charset='utf-8'>"
        f"<meta name='viewport' content='width=device-width,initial-scale=1'>{_FAVICON}"
        f"<title>{esc(title)} · QRISTrack</title>"
        f"<meta name='description' content='{esc(description)}'>"
        f"<meta property='og:title' content='{esc(title)} · QRISTrack'>"
        f"<meta property='og:description' content='{esc(description)}'>"
        f"<meta property='og:type' content='website'>"
        f"{_THEME_SCRIPT}<style>{CSS}</style></head>"
        f"<body><a class='skip' href='#konten'>Lewati ke konten</a><div class='auth-wrap'>"
        f"<div class='auth-art'>"
        f"<div class='auth-sheet s1' aria-hidden='true'></div>"
        f"<div class='auth-sheet s2' aria-hidden='true'></div>"
        f"<div class='auth-paper'><canvas id='smoke' aria-hidden='true'></canvas>"
        f"<div class='auth-grain' aria-hidden='true'></div>"
        f"<div class='auth-quote auth-rise' style='--i:1'>"
        f"<p>Pembayaran masuk, tagihan lunas sendiri.</p>"
        f"<small>Verifikasi QRIS statis dari notifikasi HP toko, tanpa biaya per transaksi.</small>"
        f"</div></div></div>"
        f"<main class='auth-main' id='konten'>"
        f"<button type='button' class='auth-theme' id='auth-theme' "
        f"onclick='qrisCycleTheme();qrisPaintAuthTheme()' aria-label='Ganti mode tampilan'>"
        f"{_MOON_SVG}</button>"
        f"<div class='auth-form'>"
        f"<h1 class='auth-rise' style='--i:2'>{heading}</h1>"
        f"<p class='lede auth-rise' style='--i:3'>{lede}</p>{body}"
        f"<p class='auth-foot auth-rise' style='--i:7'><a href='/'>Beranda</a> · "
        f"<a href='/contact'>Kontak</a> · <a href='/api/docs'>Dokumentasi API</a></p>"
        f"</div></main></div>{_AUTH_JS}</body></html>"
    )


def login_page(error: str = "", allow_register: bool = True,
               email: str = "") -> str:
    reg = ("<p class='auth-alt auth-rise' style='--i:6'>Belum punya akun? "
           "<a href='/register'>Daftar</a></p>") if allow_register else ""
    return _auth_page(
        "Masuk", "Selamat datang kembali",
        "Masuk untuk memantau tagihan, QRIS, dan HP listener toko Anda.",
        f"""{flash(error)}
<form method="post" action="/login" class="auth-rise" style="--i:4">
<label for="f-email">Email</label><input id="f-email" name="email" type="email" required maxlength="150" autocomplete="email" placeholder="nama@toko.id" value="{esc(email)}">
<label for="f-password">Password</label>{_pw_field("f-password", "current-password")}
<button type="submit" class="auth-submit"><span>Masuk</span>{_ICON_ARROW}</button></form>{reg}""",
        "Masuk ke dashboard QRISTrack untuk mengelola "
        "tagihan, QRIS, dan perangkat listener Anda.")


def register_page(error: str = "", name: str = "", email: str = "",
                  allow_register: bool = True) -> str:
    return _auth_page(
        "Daftar", "Buat akun merchant",
        "Mulai terima pembayaran QRIS yang terverifikasi otomatis dari HP toko Anda.",
        f"""{flash(error)}
<form method="post" action="/register" class="auth-rise" style="--i:4">
<label for="f-name">Nama toko</label><input id="f-name" name="name" required maxlength="100" autocomplete="organization" placeholder="Toko Anda" value="{esc(name)}">
<label for="f-email-2">Email</label><input id="f-email-2" name="email" type="email" required maxlength="150" autocomplete="email" placeholder="nama@toko.id" value="{esc(email)}">
<label for="f-password-2">Password</label>{_pw_field("f-password-2", "new-password", ' minlength="8" maxlength="256" aria-describedby="pw-hint"')}
<p class="hint" id="pw-hint">Minimal 8 karakter.</p>
<button type="submit" class="auth-submit"><span>Daftar</span>{_ICON_ARROW}</button></form>
<p class="auth-alt auth-rise" style="--i:6">Sudah punya akun? <a href="/login">Masuk</a></p>""",
        "Daftar akun merchant QRISTrack: deteksi pembayaran "
        "QRIS otomatis tanpa biaya per transaksi.")


def forbidden_page(session) -> str:
    return layout("Akses ditolak", session, """
<div class="card" style="max-width:560px;margin:40px auto;text-align:center">
<h2>403 — Akses ditolak</h2>
<p class="muted">Halaman ini khusus operator server. Akun Anda tidak
memiliki akses ke data operator.</p>
<p><a class="btn" href="/dashboard">Ke dashboard</a></p>
</div>""")


def not_found_page(allow_register: bool = True) -> str:
    return layout("Halaman tidak ditemukan", None, """
<div class="card" style="max-width:560px;margin:40px auto;text-align:center">
<h2>404 — Halaman tidak ditemukan</h2>
<p class="muted">Alamat yang Anda buka tidak ada di server ini. Periksa
kembali tautannya, atau mulai dari halaman utama.</p>
<p><a class="btn" href="/">Ke halaman utama</a>
<a class="btn" href="/contact">Kontak</a></p>
</div>""", allow_register=allow_register)


def contact_messages_page(session, messages: list) -> str:
    rows = ""
    for m in messages:
        rows += (
            f"<tr><td>{ts(m['created_at'])}</td>"
            f"<td>{esc(m['name'])}</td>"
            f"<td><a href='mailto:{esc(m['email'])}'>{esc(m['email'])}</a></td>"
            f"<td style='white-space:pre-wrap'>{esc(m['message'])}</td></tr>")
    body = (f"<table><tr><th scope=\"col\">Waktu</th><th scope=\"col\">Nama</th>"
            f"<th scope=\"col\">Email</th><th scope=\"col\">Pesan</th></tr>"
            f"{rows}</table>"
            if rows else _empty_state(
                _ICON_MAIL, "Belum ada pesan",
                "Pesan yang dikirim pengunjung lewat halaman kontak publik "
                "akan muncul di sini, lengkap dengan alamat email untuk dibalas."))
    return layout("Pesan Kontak", session, f"""
<div class="card"><h2>Pesan Kontak</h2>
<p class="muted">Pesan masuk dari formulir di halaman kontak publik,
terbaru di atas. Klik alamat email untuk membalas lewat aplikasi email Anda.</p>
{body}</div>""")


def active_badge(active) -> str:
    if active:
        return "<span class='badge online'>Aktif</span>"
    return "<span class='badge offline'>Nonaktif</span>"


def status_badge(status: str) -> str:
    label = {"paid": "Lunas", "pending": "Menunggu", "expired": "Kedaluwarsa",
             "cancelled": "Dibatalkan", "delivered": "Terkirim",
             "failed": "Gagal"}.get(status, status)
    return f"<span class='badge {esc(status)}'>{esc(label)}</span>"


_RELOAD_GUARD = (
    "var lastAct=0;"
    "['pointerdown','keydown','input','focusin','wheel','touchmove','scroll']"
    ".forEach(function(ev){"
    "document.addEventListener(ev,function(){lastAct=Date.now()},{passive:true})});"
    "function qrisBusy(){var a=document.activeElement;var tag=a?a.tagName:'';"
    "return tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT'||tag==='BUTTON'"
    "||tag==='A'||(Date.now()-lastAct<8000)}"
    "function qrisReload(){if(qrisBusy()){setTimeout(qrisReload,3000)}"
    "else{try{sessionStorage.setItem('qris-norise','1')}catch(e){}"
    "location.reload()}}"
)


def _poll_script(snapshot: dict, url: str, reload_on_missing: bool = False) -> str:
    """Polling status invoice; muat ulang hanya bila status berubah dan
    pengguna sedang tidak berinteraksi (tidak membajak fokus/scroll).

    reload_on_missing: muat ulang juga bila tagihan di snapshot tidak lagi
    ada di daftar respons (tab terfilter: tagihan yang berubah status keluar).
    Respons tanpa daftar (mis. galat 500) diabaikan."""
    import json as _json
    snap = _json.dumps(snapshot).replace("</", "<\\/")
    return (
        "<script>(function(){"
        f"var snap={snap};var url={js_str(url)};"
        f"var miss={'true' if reload_on_missing else 'false'};"
        + _RELOAD_GUARD +
        "setInterval(function(){"
        "fetch(url,{headers:{'Accept':'application/json'}})"
        ".then(function(r){return r.json();})"
        ".then(function(d){var list=d.invoices||[d];var seen=0;"
        "for(var i=0;i<list.length;i++){var it=list[i];if(snap[it.id]!==undefined){seen++;"
        "if(snap[it.id]!==it.status){qrisReload();return;}}}"
        "if(miss&&d.invoices&&seen<Object.keys(snap).length)qrisReload();})"
        ".catch(function(){});"
        # 1 dtk agar status lunas tampil < 3 dtk setelah notifikasi masuk.
        "},1000);})();</script>"
    )


def _device_poll_script(snapshot: dict) -> str:
    """Polling status perangkat; muat ulang hanya bila status online berubah
    dan pengguna sedang tidak berinteraksi."""
    import json as _json
    snap = _json.dumps(snapshot).replace("</", "<\\/")
    return (
        "<script>(function(){"
        f"var snap={snap};"
        + _RELOAD_GUARD +
        "setInterval(function(){"
        "fetch('/devices?format=json',{headers:{'Accept':'application/json'}})"
        ".then(function(r){return r.json();})"
        ".then(function(d){var list=d.devices||[];"
        "if(list.length!==Object.keys(snap).length){qrisReload();return;}"
        "for(var i=0;i<list.length;i++){var it=list[i];"
        "if(snap[it.id]!==undefined&&snap[it.id]!==it.state){qrisReload();return;}}})"
        ".catch(function(){});"
        "},15000);})();</script>"
    )


OUTCOME_LABELS = {"paid": "Lunas", "paid_late": "Lunas (telat)",
                  "unmatched": "Tidak cocok",
                  "ignored": "Diabaikan", "invalid": "Tidak terbaca",
                  "duplicate": "Duplikat"}


def outcome_label(outcome: str) -> str:
    return OUTCOME_LABELS.get(outcome, outcome)


_OUTCOME_BADGE = {"paid": "paid", "paid_late": "paid",
                  "unmatched": "pending", "invalid": "failed"}


def outcome_badge(outcome: str) -> str:
    cls = _OUTCOME_BADGE.get(outcome, "")
    return f"<span class='badge {cls}'>{esc(outcome_label(outcome))}</span>"


def dashboard_page(session, stats: dict, invoices: list, events: list) -> str:
    core_done = [bool(stats.get('has_qris')), bool(stats.get('has_device')),
                 bool(stats.get('has_invoice'))]
    done_count = sum(core_done)
    current = next((i + 1 for i, d in enumerate(core_done) if not d), 4)

    def qs_step(done, num, title, desc, href, cta):
        num_html = ("<div class='qs-num done' aria-label='Selesai'>✓</div>"
                    if done else f"<div class='qs-num'>{num}</div>")
        action = ("<span class='qs-done'>✓ Selesai</span>" if done
                  else f"<a class='btn' href='{href}'>{cta}</a>")
        is_current = (num == current)
        chip = "<span class='qs-next'>Langkah berikutnya</span>" if is_current else ""
        cls = "qs-step current" if is_current else "qs-step"
        return (f"<div class='{cls}'>{num_html}<div class='card qs-body'>{chip}"
                f"<h3>{title}</h3><p class='muted'>{desc}</p>{action}</div></div>")

    pct = round(done_count * 100 / 3)
    banner = quickstart = ""
    if done_count == 3:
        _qs_close = ("<button type='button' class='qs-close' "
                     "aria-label='Tutup pemberitahuan ini'>×</button>")
        if stats.get('devices_online', 0):
            banner = f"""
<div class="qs-done-bar" id="qs-banner" data-variant="done" role="status"><span>✓ Quickstart selesai: QRIS, HP listener, dan
tagihan pertama sudah beres. Pembayaran terdeteksi otomatis.
<a href="/settings">Sambungkan sistem Anda (opsional) →</a></span>{_qs_close}</div>"""
        else:
            banner = f"""
<div class="qs-done-bar warn" id="qs-banner" data-variant="warn" role="alert"><span>⚠ Quickstart sudah selesai, tetapi HP listener sedang tidak aktif.
Tidak ada HP yang berkontak dalam 7 menit terakhir, jadi pembayaran tidak akan
terdeteksi otomatis. <a href="/devices">Periksa halaman Perangkat →</a></span>{_qs_close}</div>"""
        banner += _QS_BANNER_SCRIPT
    else:
        quickstart = f"""
<section class="card span3"><h2>Quickstart</h2>
<p class="muted">Empat langkah sampai pembayaran QRIS Anda terdeteksi otomatis:
HP Android di toko membaca notifikasi "pembayaran diterima" dari aplikasi
merchant (DANA, GoPay Merchant, dll.), lalu server mencocokkannya dengan
tagihan dan menandainya lunas.</p>
<div class="qs-progress"><span class="muted"><b>{done_count} dari 3</b> langkah inti selesai</span>
<span class="qs-bar" role="progressbar" aria-valuenow="{pct}" aria-valuemin="0"
aria-valuemax="100" aria-label="Kemajuan Quickstart"><i style="width:{pct}%"></i></span></div>
<div class="qs-steps">
{qs_step(core_done[0], 1, "Tambahkan QRIS toko Anda",
         "Unggah foto atau screenshot QRIS statis dari aplikasi merchant Anda; "
         "payload terbaca otomatis di browser.", "/qris", "Tambah QRIS")}
{qs_step(core_done[1], 2, "Hubungkan HP listener",
         "Pasang aplikasi QRISTrack di HP toko, buat kode pairing, "
         "lalu pindai QR-nya dari aplikasi.", "/devices", "Hubungkan HP")}
{qs_step(core_done[2], 3, "Buat tagihan pertama",
         "Isi nominal dan tunjukkan QR ke pembeli. Pembayaran terdeteksi "
         "dan tercatat lunas otomatis.", "/invoices/new", "Buat tagihan")}
{qs_step(False, 4, "Sambungkan sistem Anda (opsional)",
         "Ambil API key dan atur webhook agar panel atau toko online Anda "
         "langsung tahu saat pembayaran lunas. Lihat menu Dokumentasi API "
         "untuk contohnya.", "/settings", "Buka Pengaturan")}
</div></section>"""

    # Kartu sapaan: ajakan menuju langkah yang paling berguna sekarang.
    if done_count < 3:
        cta_href, cta = (("/qris", "Tambah QRIS"), ("/devices", "Hubungkan HP"),
                         ("/invoices/new", "Buat tagihan"))[current - 1]
        hello_text = (f"Selesaikan {3 - done_count} langkah lagi agar pembayaran "
                      f"QRIS terdeteksi otomatis.")
    else:
        cta_href, cta = "/invoices/new", "Buat tagihan"
        hello_text = (f"{stats['pending']} tagihan sedang menunggu pembayaran."
                      if stats['pending'] else
                      "Tidak ada tagihan yang menunggu pembayaran.")
    hello = f"""
<section class="card span2 hello"><div><h2>{_greeting()}, {esc(session['merchant_name'])}</h2>
<p>{hello_text}</p><a class="btn" href="{cta_href}">{cta} →</a></div>{_COUNTER_ART}</section>"""

    # Sorotan: pendapatan 7 hari vs 7 hari sebelumnya + konversi 30 hari.
    daily = stats.get("daily") or []
    last7 = sum(d[1] for d in daily[-7:])
    prev7 = sum(d[1] for d in daily[-14:-7])
    paid30, done30 = stats.get("paid_30d", 0), stats.get("done_30d", 0)
    if done30:
        conv = paid30 / done30
        conv_html = (_tick_bar(conv) + "<div class='legend'>"
                     f"<span><i></i>Lunas {round(conv * 100)}% dari tagihan selesai</span>"
                     "<span><i class='t3'></i>Kedaluwarsa atau batal</span></div>")
    else:
        conv_html = (_tick_bar(0) + "<div class='legend'><span>Belum ada tagihan "
                     "selesai dalam 30 hari terakhir.</span></div>")
    sorotan = f"""
<section class="card"><div class="card-h"><h3>{_ICON_BULB}Sorotan</h3></div>
<div class="hl-label">Pendapatan 7 hari</div><div class="hl-value">{rp(last7)}</div>
{_change(last7, prev7, "dari 7 hari sebelumnya")}{conv_html}</section>"""

    offline = stats['devices'] - stats['devices_online']
    dev_badge = (f" <span class='badge offline'>{offline} offline</span>"
                 if offline > 0 else "")
    stat_cards = f"""
<div class="card stat-card"><div><span class="stat-ico">{_ICON_CLOCK}</span><div class="stat-label">Menunggu pembayaran</div><div class="stat">{stats['pending']}</div><div class="muted">tagihan belum dibayar</div></div>
<a class="btn ghost sm" href="/invoices">Lihat tagihan →</a></div>
<div class="card stat-card"><div><span class="stat-ico">{_ICON_PHONE}</span><div class="stat-label">HP listener aktif</div><div class="stat">{stats['devices_online']}/{stats['devices']}</div>{dev_badge}<div class="muted">terhubung dalam 7 menit terakhir</div></div>
<a class="btn ghost sm" href="/devices">Lihat perangkat →</a></div>
<div class="card stat-card"><div><span class="stat-ico">{_ICON_WALLET}</span><div class="stat-label">Lunas hari ini</div><div class="stat">{rp(stats['paid_today'])}</div><div class="muted">{stats['paid_count']} transaksi</div></div>
<a class="btn ghost sm" href="/analytics">Lihat analitik →</a></div>"""

    chart_body = (_revenue_chart(daily) if daily else _empty_state(
        _ICON_TREND, "Belum ada data pendapatan",
        "Grafik terisi setelah ada tagihan yang lunas."))
    chart = f"""
<section class="card span2"><div class="card-h"><h3>{_ICON_TREND}Pendapatan 14 hari</h3>
<a class="btn ghost sm" href="/analytics">Analitik</a></div>
<div class="hl-label">Total lunas</div><div class="hl-value">{rp(sum(d[1] for d in daily))}</div>
<div class="chg-row">{sum(d[2] for d in daily)} transaksi lunas</div>{chart_body}</section>"""

    out = stats.get("outcomes") or {}
    n_paid = out.get("paid", 0) + out.get("paid_late", 0)
    n_unmatched = out.get("unmatched", 0)
    n_other = sum(out.values()) - n_paid - n_unmatched
    n_total = n_paid + n_unmatched + n_other
    parts = (("Lunas", n_paid, "t1"), ("Tidak cocok", n_unmatched, "t2"),
             ("Lainnya", n_other, "t3"))
    part_rows = "".join(
        f"<tr><td><span class='mk {tone}'></span>{label}</td><td>{n}</td>"
        f"<td>{round(n * 100 / n_total) if n_total else 0}%</td></tr>"
        for label, n, tone in parts)
    breakdown = f"""
<section class="card"><div class="card-h"><h3>{_ICON_PIE}Notifikasi 30 hari</h3></div>
<div class="dial-box">{_tick_dial([n for _, n, _ in parts])}
<div class="dial-c"><span>Total notifikasi</span><b>{n_total}</b></div></div>
<table class="breakdown"><caption class="sr-only">Notifikasi 30 hari menurut hasil</caption>{part_rows}</table></section>"""

    def _ev_amount(e):
        return rp(e['amount']) if e['amount'] is not None else 'Nominal tidak terbaca'

    ev_rows = "".join(
        f"<div class='list-row'><span class='list-ico'>{_ICON_BELL}</span>"
        f"<div class='list-main'><b>{_ev_amount(e)}</b>"
        f"<span>{esc(e['pkg'])} · {ago(e['received_at']) or ts(e['received_at'])}</span></div>"
        f"{outcome_badge(e['outcome'])}</div>"
        for e in events[:5])
    ev_body = (f"<div class='list'>{ev_rows}</div>" if ev_rows else _empty_state(
        _ICON_BELL, "Belum ada notifikasi",
        "Notifikasi muncul setelah HP listener terhubung dan ada pembayaran masuk."))
    notif = f"""
<section class="card"><div class="card-h"><h3>{_ICON_BELL}Notifikasi terakhir</h3></div>
{ev_body}
<div class="card-f"><a class="btn ghost" href="/events">Lihat semua notifikasi</a></div></section>"""

    inv_rows = "".join(
        f"<tr><td><a href='/invoices/{i['id']}'>{esc(i['description'] or i['id'][:8])}</a>"
        f"<span class='sub'>{ts(i['created_at'])}</span></td>"
        f"<td>{rp(i['payable'])}</td><td>{status_badge(i['status'])}</td></tr>"
        for i in invoices)
    inv_body = (f"<table><tr><th scope=\"col\">Tagihan</th><th scope=\"col\">Nominal bayar</th>"
                f"<th scope=\"col\">Status</th></tr>{inv_rows}</table>"
                if inv_rows else _empty_state(
                    _ICON_LIST, "Belum ada tagihan",
                    "Tagihan yang Anda buat akan tampil di sini beserta statusnya.",
                    "/invoices/new", "+ Buat tagihan pertama"))
    inv_card = f"""
<section class="card span2"><div class="card-h"><h3>{_ICON_LIST}Tagihan terakhir</h3>
<a class="btn ghost sm" href="/invoices/new">+ Buat tagihan</a></div>{inv_body}</section>"""

    content = (banner + "<div class='dash'>" + hello + sorotan + quickstart
               + chart + breakdown + stat_cards + notif + inv_card + "</div>")
    return layout("Dasbor", session, content
        + _poll_script({i["id"]: i["status"] for i in invoices}, "/invoices?format=json"))


def _invoice_row(i) -> str:
    st = i["status"]
    note = ""
    if st == "pending":
        note = f"<span class='sub'>Berlaku sampai {_ts_short(i['expires_at'])}</span>"
    elif st == "paid" and i["paid_at"]:
        note = f"<span class='sub'>Dibayar {_ts_short(i['paid_at'])}</span>"
    test = "" if i["livemode"] else "<span class='badge'>Uji</span>"
    label = esc(i["description"] or i["id"][:8])
    return (f"<tr><td><a href='/invoices/{i['id']}' title='{label}'>{label}</a>"
            f"<span class='sub'>{test}{_ts_short(i['created_at'])}</span></td>"
            f"<td class='num'>{rp(i['payable'])}"
            f"<span class='sub'>{rp(i['amount'])} + kode {i['unique_code']}</span></td>"
            f"<td>{status_badge(st)}{note}</td></tr>")


def invoices_page(session, invoices: list, status: str | None = None,
                  page: int = 1, has_next: bool = False,
                  counts: dict | None = None) -> str:
    counts = counts or {}
    total = sum(counts.values())
    cur = ' aria-current="page"'
    tabs = "".join(
        f"<a href='{'/invoices' if not v else '/invoices?status=' + v}'"
        f"{cur if (v or None) == status else ''}>{label} "
        f"<span class=\"count\">{total if not v else counts.get(v, 0)}</span></a>"
        for v, label in (("", "Semua"), ("pending", "Menunggu"), ("paid", "Lunas"),
                         ("expired", "Kedaluwarsa"), ("cancelled", "Dibatalkan")))

    params = f"status={status}" if status else ""
    pager = _pager("/invoices", params, page, has_next, "Halaman tagihan")
    if invoices:
        body = ("<table><tr><th scope=\"col\">Tagihan</th><th scope=\"col\" class=\"num\">Total bayar</th>"
                "<th scope=\"col\">Status</th></tr>"
                + "".join(_invoice_row(i) for i in invoices) + "</table>")
    elif total and page > 1:
        body = _empty_page(_ICON_LIST, "tagihan", "/invoices", params)
    elif total:
        body = _empty_state(_ICON_LIST, "Tidak ada tagihan di sini",
                            "Belum ada tagihan dengan status ini.",
                            "/invoices", "Lihat semua tagihan")
    else:
        body = _empty_state(
            _ICON_LIST, "Belum ada tagihan",
            "Buat tagihan pertama Anda: isi nominal, tunjukkan QR ke pembeli, "
            "dan pembayaran akan terdeteksi lunas otomatis.",
            "/invoices/new", "+ Buat tagihan pertama")
    poll = "/invoices?format=json" + (f"&status={status}" if status else "") + (
        f"&page={page}" if page > 1 else "")
    return layout("Tagihan", session, f"""
<section class="card inv-card"><div class="card-h"><h3>{_ICON_LIST}Daftar tagihan</h3>
<div class="card-h-actions"><a class='btn ghost sm' href='/invoices/export.csv'>Unduh CSV</a>
<a class='btn sm' href='/invoices/new'>+ Buat tagihan</a></div></div>
<p class="muted card-sub">Total bayar adalah nominal ditambah kode unik Rp1 sampai Rp999, supaya pembayaran cocok otomatis ke tagihan yang benar.</p>
<nav class="filter" aria-label="Saring status tagihan">{tabs}</nav>
{body}{pager}</section>"""
        + _poll_script({i["id"]: i["status"] for i in invoices}, poll, reload_on_missing=bool(status)))


def invoice_new_page(session, qris_list: list, error: str = "",
                     amount: str = "", description: str = "",
                     qris_id: str = "") -> str:
    opts = "".join(
        f"<option value='{q['id']}'"
        f"{' selected' if str(q['id']) == str(qris_id) else ''}>"
        f"{esc(q['label'])}</option>" for q in qris_list)
    return layout("Buat Tagihan", session, f"""
<div class="card"><h2>Buat Tagihan</h2>{flash(error)}
<p class="muted">Isi nominal yang harus dibayar pembeli. Sistem menambahkan kode
unik kecil dan membuat QR dinamis — pembeli memindai QR itu, dan pembayaran
terdeteksi otomatis dalam hitungan detik.</p>
<form method="post" action="/invoices">{csrf_input(session)}
<label for="f-amount">Nominal (rupiah)</label><input id="f-amount" class="amount-input" name="amount" type="text" inputmode="numeric" required maxlength="19" placeholder="50.000" value="{esc(amount)}">
<p class="muted">Titik ribuan terisi otomatis — cukup ketik angkanya.</p>
<label for="f-description">Deskripsi</label><input id="f-description" name="description" maxlength="255" placeholder="Order #123 / Top-up saldo" value="{esc(description)}">
<p class="muted">Catatan untuk Anda sendiri, tampil di daftar tagihan.</p>
<label for="f-qris_id">Akun QRIS</label><select id="f-qris_id" name="qris_id">{opts}</select>
<p class="muted">QRIS mana yang menerima uangnya. Bila hanya satu, biarkan saja.</p>
<button type="submit">Buat &amp; tampilkan QR</button></form></div>""" + _AMOUNT_JS)


def invoice_detail_page(session, inv: dict, ok: str = "") -> str:
    mark = ""
    if inv["status"] in ("pending", "expired"):
        # Tagihan kedaluwarsa tetap bisa dilunaskan manual: pembayaran
        # telat (mis. HP/tunnel mati semalam) tidak jalan buntu.
        confirm = (
            "Tagihan ini sudah kedaluwarsa. Tandai lunas manual? Gunakan "
            "hanya bila pembayaran telatnya sudah benar-benar Anda terima "
            "di luar deteksi otomatis."
            if inv["status"] == "expired" else
            "Tandai lunas manual? Gunakan hanya bila pembayaran sudah "
            "benar-benar Anda terima di luar deteksi otomatis.")
        mark = (f"<form method='post' action='/invoices/{inv['id']}/mark-paid' "
                f"onsubmit=\"return confirm('{confirm}')\">"
                f"{csrf_input(session)}<button class='ghost' type='submit'>Tandai lunas manual</button></form>")
        if inv["status"] == "expired":
            mark += ("<p class=\"muted\">Tagihan ini sudah kedaluwarsa, tetapi "
                     "pembayaran yang masuk terlambat tetap bisa dilunaskan "
                     "manual dengan tombol di atas.</p>")
    return layout("Detail Tagihan", session, f"""
<div class="card"><h2>{esc(inv['description'] or 'Tagihan')}</h2>{flash(ok=ok)}
<p>Total bayar: <b style="font-size:22px">{rp(inv['payable'])}</b>
<span class="muted">(nominal {rp(inv['amount'])} + kode unik {inv['uniqueCode']} —
kode unik membuat pembayaran ini bisa dikenali otomatis)</span></p>
<p>Status: {status_badge(inv['status'])} · Berlaku s.d. {ts(inv['expiresAt'])} · QRIS: {esc(inv['qrisLabel'])}</p>
<p class="muted">Tunjukkan QR di bawah ke pembeli, atau kirim tautan halaman
bayar ini: <a href="/pay/{inv['id']}">/pay/{inv['id']}</a> — status di halaman
itu berubah sendiri saat lunas.</p>
<div class="qr" id="qr"></div>
<details><summary class="muted">Teks QR (untuk developer)</summary>
<code>{esc(inv['qrString'])}</code></details>
<div style="margin-top:14px">{mark}</div></div>
<script src="/static/qrcode.js"></script>
<script>
var qr = qrcode(0, 'M'); qr.addData({js_str(inv['qrString'])}); qr.make();
document.getElementById('qr').innerHTML = qr.createSvgTag({{cellSize:4, margin:8, scalable:true}});
</script>""" + (_poll_script({inv["id"]: inv["status"]},
                             f"/invoices/{inv['id']}?format=json")
               if inv["status"] == "pending" else ""))


_ICON_UPLOAD = _icon("M12 15V4M7 9l5-5 5 5M4 15v4a1 1 0 001 1h14a1 1 0 001-1v-4")
_ICON_PLUS = _icon("M12 5v14M5 12h14")
_PROVIDER_NAMES = {"dana": "DANA", "gopay": "GoPay", "ovo": "OVO",
                   "shopeepay": "ShopeePay", "linkaja": "LinkAja", "bca": "BCA",
                   "bri": "BRI", "bni": "BNI", "mandiri": "Mandiri", "bsi": "BSI"}


def _provider_name(raw) -> str:
    """Nama provider untuk tampilan; nilai yang tersimpan tidak diubah."""
    raw = (raw or "").strip()
    return _PROVIDER_NAMES.get(raw.lower(), raw)


def qris_page(session, qris_list: list, error: str = "", ok: str = "",
              form: dict | None = None) -> str:
    form = form or {}

    def val(name: str) -> str:
        return esc(form.get(name, ""))

    def row(q) -> str:
        provider = esc(_provider_name(q["provider"])) or "Provider belum diisi"
        nmid = (f"<span class='mono'>{esc(q['nmid'])}</span>" if q["nmid"]
                else "<span class='muted'>Tidak diisi</span>")
        return (f"<tr><td><strong>{esc(q['label'])}</strong>"
                f"<span class='sub'>{provider}</span></td><td>{nmid}</td>"
                f"<td>{active_badge(q['usable'])}</td><td>{ts(q['created_at'])}</td></tr>")

    if qris_list:
        body = ("<table><tr><th scope=\"col\">QRIS</th><th scope=\"col\">NMID</th>"
                "<th scope=\"col\">Status</th><th scope=\"col\">Ditambahkan</th></tr>"
                + "".join(row(q) for q in qris_list) + "</table>")
        head_extra = (f"<span class='badge'>{len(qris_list)}</span></h3>"
                      "<a class='btn ghost sm' href='#tambah'>+ Tambah QRIS</a>")
    else:
        body = _empty_state(
            _ICON_QR, "Belum ada QRIS",
            "Tambahkan QRIS toko Anda lewat formulir di bawah. Ini langkah "
            "pertama agar tagihan bisa dibuat.")
        head_extra = "</h3>"
    providers = "".join(f"<option value='{k}'>{v}</option>"
                        for k, v in _PROVIDER_NAMES.items())
    return layout("Akun QRIS", session, f"""{flash(error, ok)}
<section class="card"><div class="card-h"><h3>{_ICON_QR}QRIS terdaftar {head_extra}</div>
<p class="muted card-sub">Setiap tagihan memakai QR dinamis yang dibuat dari QRIS di
sini. Uang tetap masuk ke akun QRIS Anda seperti biasa.</p>
{body}</section>
<section class="card" id="tambah"><div class="card-h"><h3>{_ICON_PLUS}Tambah QRIS</h3></div>
<form method="post" action="/qris">{csrf_input(session)}
<div class="qris-form">
<div class="qr-col">
<input type="file" id="qrfile" class="qr-file" accept="image/*" aria-describedby="qr-note">
<label class="qr-drop" id="qrdrop" for="qrfile">
<img id="qrpreview" alt="Pratinjau gambar QR yang diunggah" hidden>
<span class="qr-drop-ico">{_ICON_UPLOAD}</span>
<strong>Unggah gambar QR statis</strong>
<span class="muted">Pilih tangkapan layar, seret ke sini, atau tempel dengan Ctrl+V.</span>
</label>
<p id="scanmsg" class="scan-msg" role="status" aria-live="polite"></p>
<p id="qr-note" class="hint">Buka aplikasi merchant (mis. DANA Bisnis), tampilkan QR statis
toko, lalu tangkap layar. Gambar dibaca di browser Anda dan tidak dikirim ke server.</p>
</div>
<div class="qr-fields">
<div class="field-row">
<div><label for="f-label">Label</label>
<input id="f-label" name="label" required maxlength="100" placeholder="QRIS Kasir 1"
 value="{val('label')}" aria-describedby="h-label">
<p class="hint" id="h-label">Nama untuk membedakan QRIS bila Anda punya lebih dari satu.</p></div>
<div><label for="f-provider">Provider <span class="opt">opsional</span></label>
<input id="f-provider" name="provider" maxlength="50" list="qris-providers" placeholder="dana"
 value="{val('provider')}" aria-describedby="h-provider" autocomplete="off">
<datalist id="qris-providers">{providers}</datalist>
<p class="hint" id="h-provider">Aplikasi atau bank penerbit QRIS ini.</p></div>
</div>
<label for="f-nmid">NMID <span class="opt">opsional</span></label>
<input id="f-nmid" class="mono" name="nmid" maxlength="32" placeholder="ID0000000000000"
 value="{val('nmid')}" aria-describedby="h-nmid" autocomplete="off">
<p class="hint" id="h-nmid">Nomor di stiker QRIS, diawali "ID". Mencegah tagihan memakai QRIS yang salah.</p>
<label for="payload">Teks QR statis</label>
<textarea id="payload" class="mono" name="static_payload" rows="4" required maxlength="2048"
 placeholder="000201010211…" aria-describedby="h-payload" spellcheck="false">{val('static_payload')}</textarea>
<p class="hint" id="h-payload">Terisi otomatis setelah gambar terbaca. Bisa juga ditempel manual.</p>
</div>
</div>
<div class="card-f form-actions"><button type="submit">Simpan QRIS</button></div>
</form></section>""" + _QR_SCAN_SCRIPT)


_AMOUNT_JS = """<script>(function(){
document.querySelectorAll('.amount-input').forEach(function(inp){
function fmt(){var start=inp.selectionStart||0;
var before=inp.value.slice(0,start).replace(/\\D/g,'').length;
var d=inp.value.replace(/\\D/g,'').slice(0,15);
var out=d.replace(/\\B(?=(\\d{3})+(?!\\d))/g,'.');
inp.value=out;
var pos=0,count=0;
while(pos<out.length&&count<before){if(/\\d/.test(out[pos]))count++;pos++;}
try{inp.setSelectionRange(pos,pos)}catch(e){}}
inp.addEventListener('input',fmt);
if(inp.form){inp.form.addEventListener('submit',function(){
inp.value=inp.value.replace(/\\D/g,'');});}
});})();</script>"""


_QR_SCAN_SCRIPT = """
<script src="/static/jsqr.js"></script>
<script>
(function () {
  var input = document.getElementById('qrfile');
  var area = document.getElementById('payload');
  var msg = document.getElementById('scanmsg');
  var drop = document.getElementById('qrdrop');
  var preview = document.getElementById('qrpreview');
  function say(text, state) {
    msg.textContent = text;
    if (state) msg.setAttribute('data-state', state); else msg.removeAttribute('data-state');
  }
  function scan(img) {
    var scale = Math.min(1, 1600 / Math.max(img.width, img.height));
    var canvas = document.createElement('canvas');
    canvas.width = Math.round(img.width * scale);
    canvas.height = Math.round(img.height * scale);
    var ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    var data = ctx.getImageData(0, 0, canvas.width, canvas.height);
    return jsQR(data.data, data.width, data.height);
  }
  function decodeFile(file) {
    if (!file) return;
    if (file.type && file.type.indexOf('image/') !== 0) { say('Berkas ini bukan gambar.', 'bad'); return; }
    say('Memindai gambar…');
    // Dibaca sebagai data: URL karena CSP img-src tidak mengizinkan blob:.
    var reader = new FileReader();
    reader.onload = function () {
      var img = new Image();
      img.onload = function () {
        preview.src = reader.result;
        preview.hidden = false;
        drop.classList.add('has-img');
        drop.querySelector('strong').textContent = 'Ganti gambar QR';
        var code = scan(img);
        if (code && code.data) {
          area.value = code.data.trim();
          say('QR terbaca (' + area.value.length + ' karakter). Periksa data lalu simpan.', 'ok');
        } else {
          say('QR tidak terbaca. Coba gambar yang lebih jelas dan tegak, atau tempel teks QR secara manual.', 'bad');
        }
      };
      img.onerror = function () { say('Gambar tidak bisa dibuka.', 'bad'); };
      img.src = reader.result;
    };
    reader.onerror = function () { say('Gambar tidak bisa dibaca.', 'bad'); };
    reader.readAsDataURL(file);
  }
  input.addEventListener('change', function () { decodeFile(input.files[0]); });
  drop.addEventListener('dragover', function (e) { e.preventDefault(); drop.classList.add('drag'); });
  drop.addEventListener('dragleave', function () { drop.classList.remove('drag'); });
  drop.addEventListener('drop', function (e) {
    e.preventDefault();
    drop.classList.remove('drag');
    decodeFile(e.dataTransfer && e.dataTransfer.files[0]);
  });
  document.addEventListener('paste', function (e) {
    var items = (e.clipboardData || {}).items || [];
    for (var i = 0; i < items.length; i++) {
      if (items[i].type.indexOf('image/') === 0) { decodeFile(items[i].getAsFile()); break; }
    }
  });
})();
</script>"""


def _device_row(session, d) -> str:
    name = esc(d["name"] or "Tanpa nama")
    version = f"Versi {esc(d['app_version'])}" if d["app_version"] else "Versi belum diketahui"
    if d["last_seen_at"]:
        last = f"{_ts_short(d['last_seen_at'])}<span class='sub'>{ago(d['last_seen_at'])}</span>"
    else:
        last = "<span class='muted'>Belum pernah terhubung</span>"
    action = ""
    if not d["revoked"]:
        action = (f"<form method='post' action='/devices/{d['id']}/revoke' "
                  "onsubmit=\"return confirm('Cabut HP ini? HP tersebut tidak akan bisa "
                  "mengirim notifikasi pembayaran lagi.')\">"
                  f"{csrf_input(session)}<button class='ghost' type='submit' "
                  f"aria-label='Cabut {name}'>Cabut</button></form>")
    cls = " class='revoked'" if d["revoked"] else ""
    return (f"<tr{cls}><td><strong title='{name}'>{name}</strong>"
            f"<span class='sub'>{version}</span></td><td class='last'>{last}</td>"
            f"<td>{device_badge(d)}</td><td class='act'>{action}</td></tr>")


def _online_summary(online: int, active: int) -> str:
    if not active:
        return ""
    kls = " online" if online == active else " offline" if online == 0 else ""
    return f"<span class='badge{kls}'>{online} dari {active} online</span>"


def devices_page(session, devices: list, pair_code: str = "", ok: str = "",
                 pair_link: str = "", pair_ttl: int = 900, page: int = 1,
                 shown: list | None = None, has_next: bool = False) -> str:
    all_active = [d for d in devices if not d["revoked"]]
    online = sum(device_state(d) == "online" for d in all_active)
    head_badge = _online_summary(online, len(all_active))
    shown = devices if shown is None else shown
    active = [d for d in shown if not d["revoked"]]
    revoked = [d for d in shown if d["revoked"]]
    head_action = "" if pair_code else (
        f'<form method="post" action="/devices/pair-code" class="card-h-actions">'
        f"{csrf_input(session)}<button class='btn sm' type='submit'>+ Hubungkan HP</button></form>")
    th_row = ("<tr><th scope=\"col\">Perangkat</th><th scope=\"col\">Terakhir aktif</th>"
              "<th scope=\"col\">Status</th><th scope=\"col\"><span class='sr-only'>Aksi</span></th></tr>")
    if active:
        body = ("<table>" + th_row
                + "".join(_device_row(session, d) for d in active) + "</table>")
    elif page > 1 and not shown:
        body = _empty_page(_ICON_PHONE, "HP", "/devices")
    elif all_active:
        body = ""  # HP aktif ada di halaman sebelumnya; di sini tinggal yang dicabut
    else:
        body = _empty_state(
            _ICON_PHONE, "Belum ada HP terhubung",
            "Pindai kode di atas dari aplikasi QRISTrack, lalu HP akan muncul di sini."
            if pair_code else
            "Klik <b>Hubungkan HP</b>, lalu ikuti langkah di bawah. HP inilah yang "
            "membaca notifikasi pembayaran di toko Anda.")
    if revoked:
        body += (f"<details class='dev-revoked'><summary>HP dicabut ({len(revoked)})</summary>"
                 "<table>" + th_row
                 + "".join(_device_row(session, d) for d in revoked) + "</table></details>")
    body += _pager("/devices", "", page, has_next, "Halaman perangkat")
    steps = "" if pair_code or all_active else f"""
<section class="card"><div class="card-h"><h3>{_ICON_LIST}Cara menghubungkan HP</h3></div>
<p class="muted card-sub">Cukup sekali untuk tiap HP. Setelah terhubung, aplikasi mengirim
heartbeat ke server tiap ±3 menit.</p>
<ol class="dev-steps">
<li><b>Pasang aplikasi QRISTrack</b> di HP toko, yaitu HP yang menerima notifikasi pembayaran.</li>
<li><b>Klik Hubungkan HP</b>, lalu pindai QR yang muncul dari aplikasi.</li>
<li><b>Izinkan akses notifikasi</b> saat diminta. Tanpa izin ini pembayaran tidak terbaca.</li>
<li><b>Tunggu status Online</b> di daftar. Setelah itu pembayaran terdeteksi otomatis.</li>
</ol></section>"""
    code_html = ""
    if pair_code:
        link = pair_link or f"qrislistener://pair?code={pair_code}"
        api_host = ""
        m_api = re.search(r"[?&]api=([^&]+)", link)
        if m_api:
            api_host = urllib.parse.unquote(m_api.group(1))
        known_ids = json.dumps([d["id"] for d in devices])
        code_html = (
            "<section class='card pair-card'><div class='card-h'>"
            f"<h3>{_ICON_QR}Kode pairing</h3>"
            "<span class='pair-ttl'><span id='pair-ttl-l'>Sisa waktu</span>"
            "<span class='badge pair-count' id='pair-count'>"
            f"{pair_ttl // 60}:{pair_ttl % 60:02d}</span></span></div>"
            "<div class='pair-grid'><div class='qr' id='pairqr'></div><div class='pair-info'>"
            f"<div class='pair-code' id='pair-code'>{esc(pair_code)}</div>"
            "<div class='pair-bar' aria-hidden='true'><i id='pair-bar'></i></div>"
            "<div class='pair-actions'>"
            f"<button type='button' class='ghost' onclick=\"qrisCopy({js_str(pair_code)},this)\">Salin kode</button>"
            f"<button type='button' class='ghost' onclick=\"qrisCopy({js_str(link)},this)\">Salin tautan pairing</button>"
            "</div>"
            "<p class='muted'>Pindai QR ini dari aplikasi <b>QRISTrack</b> di HP toko, "
            "atau ketik kode sekali pakai ini secara manual.</p>"
            + (f"<p class='muted pair-host'>Alamat server terisi otomatis: <code>{esc(api_host)}</code></p>"
               if api_host else "")
            + "<ol class='pair-steps'><li>Pindai QR atau ketik kode di aplikasi</li>"
            "<li>Izinkan akses notifikasi</li>"
            "<li>Tunggu HP muncul <b>Online</b> di daftar</li></ol>"
            "<div class='pair-wait' id='pair-wait' role='status'>"
            "<span class='spin' aria-hidden='true'></span> Menunggu HP terhubung…</div>"
            "</div></div>"
            "<div class='card-f form-actions pair-f'><a class='btn ghost' href='/devices'>Tutup</a>"
            f"<form method='post' action='/devices/pair-code'>{csrf_input(session)}"
            "<button class='ghost' type='submit'>Buat kode baru</button></form></div>"
            "</section>"
            "<script src=\"/static/qrcode.js\"></script>"
            f"<script>history.replaceState(null,'','/devices');var pqr=qrcode(0,'M');pqr.addData({js_str(link)});pqr.make();"
            "document.getElementById('pairqr').innerHTML="
            "pqr.createSvgTag({cellSize:4,margin:8,scalable:true});"
            f"var sisa={pair_ttl};var el=document.getElementById('pair-count');"
            "var bar=document.getElementById('pair-bar');"
            "var timer=setInterval(function(){sisa--;if(sisa<0){clearInterval(timer);"
            "el.textContent='Kedaluwarsa';el.classList.add('expired');if(bar)bar.style.width='0%';"
            "document.getElementById('pair-ttl-l').hidden=true;"
            "document.getElementById('pair-wait').textContent="
            "'Kode kedaluwarsa. Klik \"Buat kode baru\".';return}"
            "var m=Math.floor(sisa/60),s=sisa%60;"
            "el.textContent=m+':'+(s<10?'0':'')+s;"
            f"if(bar)bar.style.width=(sisa/{pair_ttl}*100)+'%' }},1000);"
            f"var known={known_ids};"
            "setInterval(function(){"
            "fetch('/devices?format=json',{headers:{'Accept':'application/json'}})"
            ".then(function(r){return r.json()})"
            ".then(function(d){var list=d.devices||[];"
            "for(var i=0;i<list.length;i++){"
            "if(known.indexOf(list[i].id)<0){"
            "var w=document.getElementById('pair-wait');"
            "w.classList.add('done');"
            "w.textContent='✓ HP terhubung! Memuat ulang…';"
            "setTimeout(function(){location.replace('/devices')},1200);return}}})"
            ".catch(function(){})},3000);"
            "</script>")
    return layout("Perangkat", session, f"""{flash(ok=ok)}{code_html}
<section class="card dev-card"><div class="card-h"><h3>{_ICON_PHONE}HP listener {head_badge}</h3>{head_action}</div>
<p class="muted card-sub">HP Android di toko yang membaca notifikasi pembayaran dan melaporkannya
ke server ini. <b>Online</b> berarti HP berkontak dalam 7 menit terakhir. Saat <b>Offline</b>,
pembayaran tidak terdeteksi sampai HP online lagi. Status di halaman ini diperbarui sendiri.</p>
{body}</section>{steps}""") \
        + ("" if pair_code else _device_poll_script(
            {d["id"]: device_state(d) for d in devices}))


def events_page(session, events: list, pending_invoices: list | None = None,
                only_unmatched: bool = False, page: int = 1,
                has_next: bool = False) -> str:
    pending_invoices = pending_invoices or []
    rows = ""
    for e in events:
        action = ""
        if e["outcome"] == "unmatched" and e["amount"] and pending_invoices:
            opts = "".join(
                f"<option value='{i['id']}'>{esc(i['description'] or i['id'][:8])} "
                f"— {rp(i['payable'])}"
                f"{' (kedaluwarsa)' if i['status'] == 'expired' else ''}</option>"
                for i in pending_invoices)
            action = (f"<form method='post' action='/events/{esc(e['id'])}/match' class='match-form' "
                      f"style='display:flex;gap:6px'>{csrf_input(session)}"
                      f"<select name='invoice_id' style='margin:0' aria-label='Pilih tagihan untuk dicocokkan manual'>{opts}</select>"
                      f"<button class='ghost' type='submit'>Cocokkan</button></form>")
        full_text = ((e['title'] or '') + ' ' + (e['text'] or '')).strip()
        if len(full_text) > 90:
            isi = (f"<details><summary>{esc(full_text[:90])}…</summary>"
                   f"<span>{esc(full_text)}</span></details>")
        else:
            isi = esc(full_text)
        rows += (f"<tr><td>{ts(e['received_at'])}</td><td>{esc(e['pkg'])}</td>"
                 f"<td>{isi}</td>"
                 f"<td>{rp(e['amount'])}</td>"
                 f"<td>{outcome_badge(e['outcome'])}</td>"
                 f"<td>{action}</td></tr>")
    empty_desc = ("Belum ada pembayaran yang tidak cocok — semua notifikasi "
                  "terbaca dan tercocokkan." if only_unmatched else
                  "Notifikasi akan muncul di sini setelah HP listener terhubung "
                  "dan ada pembayaran masuk ke QRIS Anda.")
    params = "filter=unmatched" if only_unmatched else ""
    body = (f"<table><tr><th scope=\"col\">Diterima</th><th scope=\"col\">Aplikasi</th>"
            f"<th scope=\"col\">Isi</th><th scope=\"col\">Nominal</th>"
            f"<th scope=\"col\">Hasil</th><th scope=\"col\"></th></tr>{rows}</table>"
            if rows else _empty_page(_ICON_BELL, "notifikasi", "/events", params)
            if page > 1 else _empty_state(_ICON_BELL, "Belum ada notifikasi", empty_desc))
    body += _pager("/events", params, page, has_next, "Halaman notifikasi")
    cur_all = "" if only_unmatched else " aria-current=\"page\""
    cur_un = " aria-current=\"page\"" if only_unmatched else ""
    filter_html = (f"<p class='filter'><a href='/events'{cur_all}>Semua</a> · "
                   f"<a href='/events?filter=unmatched'{cur_un}>Belum cocok saja</a></p>")
    return layout("Notifikasi", session, f"""
<div class="card"><h2>Riwayat Notifikasi Pembayaran</h2>
<p class="muted">Semua notifikasi yang dibaca HP listener dari aplikasi merchant.
Hasilnya: <b>Lunas</b> = cocok dengan tagihan dan ditandai lunas,
<b>Tidak cocok</b> = nominal tidak sama dengan tagihan mana pun (bisa dicocokkan
manual), <b>Diabaikan</b> = bukan notifikasi pembayaran,
<b>Tidak terbaca</b> = nominal tidak ditemukan dalam teks notifikasi.</p>{filter_html}
{body}
<p class="muted">Pembayaran yang tidak cocok otomatis (nominal tidak sama
persis dengan tagihan mana pun) bisa dicocokkan manual ke tagihan yang masih
menunggu atau yang sudah kedaluwarsa — pembayaran telat tetap bisa
dilunaskan.</p></div>""")


def docs_page(session, merchant, base_url: str) -> str:
    # API key disimpan sebagai hash dan tidak bisa ditampilkan lagi,
    # jadi contoh memakai placeholder yang diganti pembaca dengan
    # key-nya sendiri (ditampilkan sekali saat dibuat di Pengaturan).
    key = "qris_xxxxxxxx"
    secret = merchant["webhook_secret"] or "(belum diatur — isi di Pengaturan)"

    def sample(text: str) -> str:
        return esc(text.replace("__BASE__", base_url).replace("__KEY__", key)
                   .replace("__SECRET__", secret))

    curl_create = """curl -X POST __BASE__/api/v2/invoices \\
  -H "X-API-Key: __KEY__" \\
  -H "Content-Type: application/json" \\
  -H "Idempotency-Key: topup-12345" \\
  -d '{"amount": 50000, "description": "Topup user #123"}'"""
    resp_invoice = """HTTP/1.1 201 Created
Location: /api/v2/invoices/9f2c…
RateLimit-Limit: 120
RateLimit-Remaining: 119
X-Request-Id: 4b8f…

{
  "id": "9f2c…",
  "amount": 50000,
  "unique_code": 1,
  "payable": 50001,
  "currency": "IDR",
  "description": "Topup user #123",
  "reference_id": "INV-1001",
  "livemode": true,
  "status": "pending",
  "qr_string": "00020101021226…",
  "pay_url": "__BASE__/pay/9f2c…",
  "qris_label": "QRIS 1",
  "created_at": "2026-12-01T09:00:00Z",
  "expires_at": "2026-12-01T09:15:00Z",
  "paid_at": null
}"""
    curl_list = """curl "__BASE__/api/v2/invoices?limit=20&status=pending" \\
  -H "Authorization: Bearer __KEY__"

curl "__BASE__/api/v2/invoices?limit=20&cursor=MTcz…" \\
  -H "X-API-Key: __KEY__"

curl -X POST __BASE__/api/v2/invoices/9f2c…/cancel \\
  -H "X-API-Key: __KEY__\""""
    resp_problem = """HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://qrislistener.local/problems/validation_failed",
  "title": "Validasi gagal",
  "status": 422,
  "detail": "",
  "instance": "/api/v2/invoices",
  "code": "validation_failed",
  "errors": [
    {"field": "amount", "message": "Wajib bilangan bulat positif (rupiah)."}
  ]
}"""
    webhook_payload = """POST /webhook-anda
Content-Type: application/json
User-Agent: QRISTrack-Webhooks/1
webhook-id: evt_9f2c…
webhook-timestamp: 1735689600
webhook-signature: v1,K5oZfzN95Z9UVu1EsfQmfVNQhnkZ2pj9o9NDN/H/pI4=

{
  "id": "evt_9f2c…",
  "type": "payment.paid",
  "livemode": true,
  "created_at": "2026-12-01T09:31:12Z",
  "data": {"invoice": {"id": "9f2c…", "amount": 50000, "uniqueCode": 1,
                       "payable": 50001, "status": "paid", …}}
}"""
    verify_php = """<?php
$body = file_get_contents('php://input');
$id = $_SERVER['HTTP_WEBHOOK_ID'] ?? '';
$ts = $_SERVER['HTTP_WEBHOOK_TIMESTAMP'] ?? '';
if (abs(time() - (int)$ts) > 300) { http_response_code(403); exit; }
$key = base64_decode(str_replace('whsec_', '', '__SECRET__'));
$expected = 'v1,' . base64_encode(hash_hmac('sha256', "$id.$ts.$body", $key, true));
$ok = false;
foreach (explode(' ', $_SERVER['HTTP_WEBHOOK_SIGNATURE'] ?? '') as $sig) {
    if (hash_equals($expected, $sig)) { $ok = true; break; }
}
if (!$ok) { http_response_code(403); exit; }
$data = json_decode($body, true);
if ($data['type'] === 'payment.paid') {
    // tandai deposit lunas + tambah saldo (cek status dulu: idempoten)
}"""
    verify_node = """const crypto = require('crypto');
app.post('/webhook', express.raw({type: 'application/json'}), (req, res) => {
  const id = req.headers['webhook-id'];
  const ts = req.headers['webhook-timestamp'];
  if (Math.abs(Date.now() / 1000 - Number(ts)) > 300) return res.sendStatus(403);
  const key = Buffer.from('__SECRET__'.replace(/^whsec_/, ''), 'base64');
  const expected = 'v1,' + crypto.createHmac('sha256', key)
    .update(id + '.' + ts + '.').update(req.body).digest('base64');
  const ok = (req.headers['webhook-signature'] || '').split(' ')
    .some(sig => sig.length === expected.length &&
      crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected)));
  if (!ok) return res.sendStatus(403);
  const data = JSON.parse(req.body);
  if (data.type === 'payment.paid') { /* kredit saldo, idempoten */ }
  res.sendStatus(200);
});"""
    verify_py = """import base64, hashlib, hmac
key = base64.b64decode(secret.removeprefix("whsec_"))
expected = "v1," + base64.b64encode(
    hmac.new(key, f"{event_id}.{ts}.".encode() + body,
             hashlib.sha256).digest()).decode()
assert any(hmac.compare_digest(expected.encode(), s.encode())
           for s in signature_header.split(" "))"""
    events_sample = """curl "__BASE__/api/v2/events?after=evt_9f2c…&types=payment.paid&wait=30" \\
  -H "X-API-Key: __KEY__"
# -> {"events": [ … ], "next": "evt_a1b2…"}
# Simpan "next", kirim sebagai "after" berikutnya — tidak ada yang terlewat/dobel."""

    content = f"""
<div class="card docs"><h2>Dokumentasi API Merchant</h2>
<p class="muted"><b>Halaman ini untuk developer</b> yang menghubungkan panel,
website, atau aplikasi ke layanan ini lewat API. Bila Anda hanya memakai
dashboard secara manual, Anda tidak perlu membaca halaman ini. Semua contoh
di bawah sudah terisi otomatis dengan alamat server Anda; ganti
<code>qris_xxxxxxxx</code> dengan API key Anda. API key hanya ditampilkan
sekali saat dibuat di menu Pengaturan (server menyimpannya sebagai hash),
jadi simpan baik-baik — bila hilang, buat ulang atau buat key tambahan.</p>
<p>API ini memungkinkan website/POS/panel Anda membuat tagihan QRIS dinamis
dan menerima notifikasi pembayaran lunas secara otomatis. Versi yang
disarankan: <b>v2</b>.</p>
<p><a class="btn" href="/api/docs" target="_blank" rel="noopener">Buka Swagger UI (coba langsung)</a>
<a class="btn ghost" href="/api/v2/openapi.json" target="_blank" rel="noopener">Unduh OpenAPI 3.1 (JSON)</a></p>
<p class="muted">Base URL server ini: <code>{esc(base_url)}</code></p>

<h3>Standar yang diikuti</h3>
<table>
<tr><th scope="col">Aspek</th><th scope="col">Standar</th></tr>
<tr><td>Deskripsi API</td><td>OpenAPI Specification 3.1.0</td></tr>
<tr><td>Semantik HTTP</td><td>RFC 9110 (status code, header Location, ETag)</td></tr>
<tr><td>Format error</td><td>RFC 9457 Problem Details (<code>application/problem+json</code>)</td></tr>
<tr><td>Rate limiting</td><td>RFC 6585 (429) + header <code>RateLimit-*</code> (IETF draft)</td></tr>
<tr><td>Idempotensi</td><td>Header <code>Idempotency-Key</code> (IETF draft)</td></tr>
<tr><td>Pagination</td><td>Cursor-based (<code>next_cursor</code> / <code>has_more</code>)</td></tr>
<tr><td>Waktu</td><td>ISO 8601 UTC (<code>2026-12-01T09:00:00Z</code>)</td></tr>
<tr><td>Versioning</td><td>URI versioning (<code>/api/v2/</code>) + Semantic Versioning</td></tr>
</table>

<h3>Autentikasi</h3>
<p>Semua endpoint memerlukan API key merchant Anda. Kirim sebagai
<code>X-API-Key: {esc(key)}</code> atau <code>Authorization: Bearer {esc(key)}</code>.
API key hanya untuk server-ke-server: request dengan header
<code>Origin</code> (browser) ditolak <code>403 browser_not_allowed</code>.
Di menu Pengaturan Anda bisa membuat key tambahan dengan <b>scope</b>
(<code>invoices:read</code>, <code>invoices:write</code>, <code>events:read</code>),
pembatasan per QRIS, dan <b>mode uji</b> (<code>qris_test_…</code>). Pesan
error tersedia dalam Bahasa Indonesia dan Inggris
(<code>Accept-Language: en</code>).</p>

<h3>Quickstart — buat tagihan</h3>
<pre><code>{sample(curl_create)}</code></pre>
<p>Respons:</p>
<pre><code>{sample(resp_invoice)}</code></pre>
<p>Render <code>qr_string</code> menjadi QR di halaman pembayaran Anda,
atau arahkan pembeli ke <code>pay_url</code> (halaman bayar hosted).
Nominal persis yang dibayar pelanggan adalah <code>payable</code>
(nominal + kode unik), dan sudah tertanam di QR dinamis. Invoice berlaku
<b>15 menit</b> (atur dengan <code>expires_in_minutes</code>); pembayaran
telat masih diterima hingga 1 jam setelahnya. Parameter opsional lain:
<code>reference_id</code> (ID order Anda), <code>require_detection</code>
(tolak bila HP listener offline), <code>expected_nmid</code> (pastikan QRIS
yang benar).</p>

<h3>Referensi endpoint</h3>
<table>
<tr><th scope="col">Method &amp; Path</th><th scope="col">Fungsi</th><th scope="col">Respons sukses</th></tr>
<tr><td><code>POST /api/v2/invoices</code></td><td>Buat tagihan QRIS</td><td>201 + <code>Location</code></td></tr>
<tr><td><code>GET /api/v2/invoices</code></td><td>Daftar tagihan (filter <code>status</code>, cursor)</td><td>200</td></tr>
<tr><td><code>GET /api/v2/invoices/{{id}}</code></td><td>Detail tagihan (dukung <code>If-None-Match</code>)</td><td>200 / 304</td></tr>
<tr><td><code>POST /api/v2/invoices/{{id}}/cancel</code></td><td>Batalkan tagihan pending</td><td>200</td></tr>
<tr><td><code>POST /api/v2/invoices/{{id}}/simulate</code></td><td>Simulasikan lunas (mode uji)</td><td>200</td></tr>
<tr><td><code>GET /api/v2/events</code></td><td>Event akun: cursor + long-poll 30 dtk</td><td>200</td></tr>
<tr><td><code>GET /api/v2/qris</code></td><td>Daftar QRIS (dengan NMID)</td><td>200</td></tr>
<tr><td><code>GET /api/v2/devices</code></td><td>HP listener + status online</td><td>200</td></tr>
<tr><td><code>GET /pay/{{id}}</code></td><td>Halaman bayar hosted untuk pembeli</td><td>200</td></tr>
<tr><td><code>GET /api/v2/openapi.json</code></td><td>Spesifikasi OpenAPI 3.1</td><td>200</td></tr>
<tr><td><code>GET /api/docs</code></td><td>Swagger UI interaktif</td><td>200</td></tr>
</table>
<pre><code>{sample(curl_list)}</code></pre>

<h3>Idempotency-Key</h3>
<p>Sertakan header <code>Idempotency-Key</code> unik per operasi (mis. ID
deposit Anda). Pengulangan dengan kunci + body yang sama mengembalikan
respons awal (header <code>Idempotency-Replayed: true</code>) tanpa membuat
invoice ganda. Kunci sama dengan body berbeda ditolak <code>422</code>.</p>

<h3>Rate limiting</h3>
<p>Maksimal <b>120 request/menit</b> per API key. Setiap respons membawa
<code>RateLimit-Limit</code>, <code>RateLimit-Remaining</code>, dan
<code>RateLimit-Reset</code>. Bila terlampaui: <code>429</code> dengan
<code>Retry-After</code>.</p>

<h3>Penanganan error</h3>
<p>Semua error memakai RFC 9457 dengan field <code>code</code> yang stabil
untuk diproses program:</p>
<pre><code>{sample(resp_problem)}</code></pre>
<table>
<tr><th scope="col">HTTP</th><th scope="col">code</th><th scope="col">Arti</th></tr>
<tr><td>400</td><td><code>invalid_json</code></td><td>Body bukan JSON valid</td></tr>
<tr><td>401</td><td><code>unauthorized</code></td><td>API key tidak ada / tidak valid</td></tr>
<tr><td>403</td><td><code>browser_not_allowed</code></td><td>Request dari browser (header Origin)</td></tr>
<tr><td>403</td><td><code>forbidden_scope</code></td><td>Scope API key tidak cukup</td></tr>
<tr><td>403</td><td><code>test_mode_only</code></td><td>Simulasi hanya untuk key mode uji</td></tr>
<tr><td>404</td><td><code>invoice_not_found</code></td><td>Invoice tidak ditemukan</td></tr>
<tr><td>409</td><td><code>invoice_not_pending</code></td><td>Invoice tidak lagi pending (cancel)</td></tr>
<tr><td>409</td><td><code>detection_offline</code></td><td>Tidak ada HP listener online (require_detection)</td></tr>
<tr><td>409</td><td><code>nmid_mismatch</code></td><td>NMID QRIS tidak cocok (expected_nmid)</td></tr>
<tr><td>422</td><td><code>validation_failed</code></td><td>Validasi field gagal (lihat <code>errors</code>)</td></tr>
<tr><td>422</td><td><code>idempotency_key_reused</code></td><td>Kunci idempotensi dipakai ulang, body beda</td></tr>
<tr><td>429</td><td><code>rate_limited</code></td><td>Melebihi 120 request/menit</td></tr>
</table>

<h3>Webhook — Standard Webhooks</h3>
<p>Tambahkan sampai <b>5 endpoint</b> di menu Pengaturan, masing-masing
dengan secret (<code>whsec_…</code>) dan filter event sendiri. Rotasi
secret membuat secret lama tetap berlaku 24 jam. Hanya URL HTTPS
(loopback dikecualikan untuk pengembangan); alamat privat ditolak dan
redirect tidak diikuti. Jawab 2xx dalam 15 detik. Event yang tersedia:
<code>payment.paid</code>, <code>payment.expired</code>,
<code>payment.cancelled</code>, <code>payment.unmatched</code>,
<code>device.online</code>, <code>device.offline</code>. Contoh kiriman:</p>
<pre><code>{sample(webhook_payload)}</code></pre>
<p>Verifikasi tanda tangan sebelum memproses (format Standard Webhooks):
<code>webhook-signature = "v1," + base64(HMAC-SHA256(key, id + "." + timestamp + "." + body))</code>,
key = base64-decode(secret tanpa awalan <code>whsec_</code>). Tolak
timestamp yang menyimpang &gt; 5 menit. Pengiriman ulang otomatis selama
±3 hari (1 mnt, 5 mnt, 30 mnt, 2 jam, 5 jam, 10 jam, 24 jam, 48 jam).
Handler Anda <b>wajib idempoten</b> — pakai <code>webhook-id</code> untuk
menyaring kiriman ganda. Diagnosis kegagalan ada di menu Log Webhook.</p>
<p><b>PHP</b></p><pre><code>{sample(verify_php)}</code></pre>
<p><b>Node.js (Express)</b></p><pre><code>{sample(verify_node)}</code></pre>
<p><b>Python</b></p><pre><code>{sample(verify_py)}</code></pre>

<h3>Events API — tanpa URL publik pun tetap dapat kabar</h3>
<p><code>GET /api/v2/events</code> mengembalikan event setelah kursor
<code>after</code>, terlama dulu. Dengan <code>wait=30</code> request
menunggu sampai ada event baru (long-poll), jadi cukup diulang terus.
Event disimpan 30 hari: konsumen yang sempat mati tinggal melanjutkan
dari kursor terakhirnya.</p>
<pre><code>{sample(events_sample)}</code></pre>

<h3>Mode uji &amp; simulasi</h3>
<p>Buat API key mode <b>test</b> di Pengaturan. Key uji hanya melihat dan
membuat objek mode uji (<code>livemode: false</code>); QR-nya memakai
penerbit sintetis sehingga ditolak aplikasi pembayar, dan halaman bayar
berlabel MODE UJI. Tandai lunas dengan
<code>POST /api/v2/invoices/{{id}}/simulate</code> — webhook dan event
<code>payment.paid</code> terkirim persis seperti pembayaran sungguhan.
Key live yang memanggil simulate ditolak <code>403 test_mode_only</code>.</p>

<h3>Halaman bayar hosted</h3>
<p>Setiap invoice punya <code>pay_url</code> (<code>/pay/{{id}}</code>):
halaman publik berisi QR, nominal, dan status yang memperbarui diri
otomatis saat lunas. Arahkan pembeli ke sana bila Anda tidak ingin
merender QR sendiri.</p>

<h3>Alur integrasi (contoh panel SMM / top-up saldo)</h3>
<ol>
<li>User memilih nominal top-up → backend Anda <code>POST /api/v2/invoices</code>
dengan <code>Idempotency-Key</code> = ID deposit.</li>
<li>Simpan <code>id</code> + <code>payable</code>, tampilkan QR dari <code>qr_string</code>.</li>
<li>User membayar → notifikasi merchant terdeteksi → invoice lunas.</li>
<li>Webhook <code>payment.paid</code> masuk → verifikasi signature →
tambah saldo user (cek status deposit agar tidak dobel).</li>
<li>Tanpa URL publik: long-poll <code>GET /api/v2/events?wait=30</code>.
Cadangan: polling <code>GET /api/v2/invoices/{{id}}</code>.</li>
</ol>

<h3>Versi &amp; kompatibilitas</h3>
<p>API <b>v1</b> (<code>/api/v1/invoices</code>, format <code>{{"payment": …}}</code>)
tetap tersedia untuk integrasi lama, tetapi tidak lagi dikembangkan.
Integrasi baru gunakan v2. Perubahan yang tidak kompatibel hanya terjadi
di versi mayor baru.</p>
</div>"""
    return layout("Dokumentasi API", session, content)


_SETTINGS_DIRTY_JS = """<script>
function qrisToggleSecret(btn){
var inp=btn.parentElement.querySelector('input');
if(!inp)return;
var show=inp.type==='password';
inp.type=show?'text':'password';
btn.textContent=show?'Sembunyikan':'Lihat';
btn.setAttribute('aria-pressed',show?'true':'false');}
function qrisToggleKey(btn){
var code=document.getElementById('main-api-key');
if(!code)return;
var shown=code.dataset.shown==='1';
code.textContent=shown?code.dataset.masked:code.dataset.key;
code.dataset.shown=shown?'0':'1';
btn.textContent=shown?'Tampilkan':'Sembunyikan';
btn.setAttribute('aria-pressed',shown?'false':'true');}
(function(){
var prof=document.querySelector('form[action="/settings"]');
if(!prof)return;
var dirty=false;
prof.addEventListener('input',function(){dirty=true});
prof.addEventListener('change',function(){dirty=true});
prof.addEventListener('submit',function(){dirty=false});
window.addEventListener('beforeunload',function(e){
if(dirty){e.preventDefault();e.returnValue='';}});
document.querySelectorAll('form').forEach(function(f){
if(f===prof)return;
f.addEventListener('submit',function(e){
if(!dirty)return;
var msg=f.getAttribute('action')==='/settings/notify-test'
?'Ada perubahan di formulir Profil yang belum disimpan. '
+'Tes memakai nilai yang SUDAH tersimpan, bukan yang baru Anda ketik. '
+'Klik Simpan dulu bila ingin mengetes nilai baru. Tetap lanjut tes?'
:'Ada perubahan di formulir Profil yang belum disimpan dan akan hilang '
+'bila Anda melanjutkan. Tetap lanjut tanpa menyimpan?';
if(!confirm(msg)){e.preventDefault();}else{dirty=false;}});});
})();</script>"""


# Bagian-bagian Pengaturan: tiap bagian adalah halaman sendiri
# (/settings/<slug>), bukan lagi anchor dalam satu halaman panjang.
_SETTINGS_SECTIONS = (
    ("profil", "Profil Toko", _ICON_USER),
    ("api-key", "API Key utama", _ICON_KEY),
    ("api-keys", "API Key tambahan", _ICON_KEY),
    ("webhook", "Webhook", _ICON_HOOK),
    ("akun", "Akun &amp; Keluar", _ICON_LOGOUT),
)

# Tautan lama berbentuk /settings#<bagian> tidak bisa dialihkan di server
# (fragment tidak sampai ke server), jadi halaman indeks membaca hash
# dan mengarahkan ke halaman bagian yang sesuai.
_SETTINGS_HASH_JS = """<script>(function(){
var m={'#profil':'/settings/profil','#api-key':'/settings/api-key',
'#api-keys':'/settings/api-keys','#webhook':'/settings/webhook',
'#akun':'/settings/akun'};
var t=m[location.hash];if(t)location.replace(t);})();</script>"""


def settings_index_page(session) -> str:
    items = "".join(
        f'<a href="/settings/{slug}">{icon}{label}'
        f'<span class="chev">{_ICON_CHEV}</span></a>'
        for slug, label, icon in _SETTINGS_SECTIONS)
    return layout("Pengaturan", session, f"""
<h2>Pengaturan</h2>
<div class="card setlist">{items}</div>""" + _SETTINGS_HASH_JS)


def settings_section_page(session, merchant, section: str, ok: str = "",
                          error: str = "",
                          api_keys: list | None = None,
                          endpoints: list | None = None,
                          qris_list: list | None = None,
                          new_key: str = "", new_secret: str = "") -> str:
    flash_card = section
    api_keys = api_keys or []
    endpoints = endpoints or []
    qris_list = qris_list or []

    def _flash(card: str) -> str:
        # Banner hanya tampil di kartu asal aksi, bukan selalu di Profil.
        return flash(error=error, ok=ok) if flash_card == card else ""

    def _col(row, name, default=None):
        try:
            return row[name] if name in row.keys() else default
        except Exception:
            return default

    def _masked(row, prefix_col, last4_col, plain_col):
        prefix = _col(row, prefix_col) or ""
        last4 = _col(row, last4_col) or ""
        if not prefix and not last4:
            plain = _col(row, plain_col) or ""
            if plain.startswith("qris_"):
                prefix = "qris_test_" if plain.startswith("qris_test_") else "qris_"
                last4 = plain[-4:]
        return f"{prefix}…{last4}" if (prefix or last4) else "—"

    def _last_used(ms) -> str:
        if not ms:
            return "Belum pernah"
        rel = ago(ms)
        return ts(ms) + (f" <span class='muted'>({rel})</span>" if rel else "")

    now_ms_tpl = _now_ms()
    key_rows = ""
    for k in api_keys:
        masked = _masked(k, "key_prefix", "key_last4", "key")
        expires_at = _col(k, "expires_at")
        expired = bool(expires_at) and expires_at < now_ms_tpl
        if k["revoked"]:
            state = "Dicabut"
        elif expired:
            state = "Kedaluwarsa"
        else:
            state = "Aktif"
        action = ""
        if not k["revoked"] and not expired:
            action = (f"<form method='post' action='/settings/api-keys/{k['id']}/rotate' "
                      f"style='display:inline' onsubmit=\"return confirm('Rotasi API key ini? "
                      f"Key baru dibuat sekarang dan ditampilkan sekali; key lama "
                      f"tetap berlaku 24 jam agar sistem Anda sempat diganti.')\">"
                      f"{csrf_input(session)}"
                      f"<button class='ghost' type='submit'>Rotasi</button></form> "
                      f"<form method='post' action='/settings/api-keys/{k['id']}/revoke' "
                      f"style='display:inline' onsubmit=\"return confirm('Cabut API key ini? "
                      f"Sistem yang memakainya akan berhenti bisa mengakses API.')\">"
                      f"{csrf_input(session)}"
                      f"<button class='danger' type='submit'>Cabut</button></form>")
        mode_label = "Test (mode uji)" if k["mode"] == "test" else "Live (sungguhan)"
        scope_labels = {"invoices:read": "Lihat tagihan",
                        "invoices:write": "Buat & batalkan tagihan",
                        "events:read": "Baca event"}
        scopes_label = ", ".join(scope_labels.get(x.strip(), x.strip())
                                 for x in (k["scopes"] or "").split(",") if x.strip()) or "-"
        expiry_label = f"Berakhir {ts(expires_at)}" if expires_at else "Tanpa kedaluwarsa"
        key_rows += (f"<tr><td>{esc(k['name'] or '-')}</td><td><code>{esc(masked)}</code></td>"
                     f"<td>{mode_label}</td><td title=\"{esc(k['scopes'])}\">{esc(scopes_label)}</td>"
                     f"<td>{_last_used(_col(k, 'last_used_at'))}</td>"
                     f"<td>{esc(expiry_label)}</td>"
                     f"<td>{state}</td><td>{action}</td></tr>")
    if not key_rows:
        key_rows = "<tr><td colspan='8' class='muted'>Belum ada API key tambahan</td></tr>"
    qris_opts = "".join(
        f"<label class='check'><input type='checkbox' name='qris_ids' "
        f"value='{q['id']}' style='width:auto'> {esc(q['label'])}</label>"
        for q in qris_list)
    if not qris_opts:
        qris_opts = ("<p class='muted'>Belum ada QRIS — tambahkan dulu di "
                     "menu <a href='/qris'>QRIS</a> agar bisa dibatasi "
                     "per QRIS.</p>")
    ep_rows = ""
    for ep in endpoints:
        ep_rows += (
            f"<tr><td><code>{esc(ep['url'])}</code></td><td>{esc(ep['events'])}</td>"
            f"<td><code>{esc(ep['secret'][:11])}…</code></td><td>"
            f"<form method='post' action='/settings/webhook-endpoints/{ep['id']}/test' "
            f"style='display:inline'>{csrf_input(session)}"
            f"<button class='ghost' type='submit'>Tes kirim</button></form> "
            f"<form method='post' action='/settings/webhook-endpoints/{ep['id']}/rotate' "
            f"style='display:inline' onsubmit=\"return confirm('Rotasi secret endpoint ini? "
            f"Secret baru dibuat sekarang; secret lama tetap berlaku 24 jam "
            f"agar server Anda sempat diganti.')\">{csrf_input(session)}"
            f"<button class='ghost' type='submit'>Rotasi secret</button></form> "
            f"<form method='post' action='/settings/webhook-endpoints/{ep['id']}/delete' "
            f"style='display:inline' onsubmit=\"return confirm('Hapus endpoint webhook ini? "
            f"Server tidak akan mengirim pemberitahuan ke URL tersebut lagi.')\">"
            f"{csrf_input(session)}"
            f"<button class='danger' type='submit'>Hapus</button></form></td></tr>")
    if not ep_rows:
        ep_rows = ("<tr><td colspan='4' class='muted'>Belum ada endpoint — "
                   "webhook lama di halaman Profil Toko dipakai bila "
                   "diisi</td></tr>")
    new_key_html = ""
    new_main_key_html = ""
    if new_key:
        copy_btn = (f"<button type=\"button\" class=\"ghost\" "
                    f"onclick=\"qrisCopy({js_str(new_key)},this)\">Salin</button>")
        if flash_card == "api-key":
            new_main_key_html = (
                f"<div class='ok'>API key utama Anda (simpan sekarang, hanya "
                f"ditampilkan sekali): <code>{esc(new_key)}</code> {copy_btn}</div>")
        else:
            new_key_html = (f"<div class='ok'>API key baru (simpan sekarang, tidak "
                            f"ditampilkan lagi): <code>{esc(new_key)}</code> "
                            f"{copy_btn}</div>")
    new_secret_html = ""
    if new_secret:
        new_secret_html = (f"<div class='ok'>Secret webhook baru: "
                           f"<code>{esc(new_secret)}</code></div>")
    cards = {}
    cards["profil"] = f"""<div class="card" id="profil">{_flash("profil")}
<p class="muted">Pengaturan toko dan integrasi. Untuk pemakaian biasa Anda hanya
perlu mengisi <b>Nama toko</b>; bagian lain bersifat opsional untuk developer
atau kebutuhan khusus.</p>
<form method="post" action="/settings">{csrf_input(session)}
<label for="f-name-2">Nama toko</label><input id="f-name-2" name="name" maxlength="100" value="{esc(merchant['name'])}">
<p class="muted">Tampil di halaman bayar yang dilihat pembeli.</p>
<h3>Webhook lama (untuk developer)</h3>
<p class="muted">Ini cara lama: satu URL webhook untuk semua pemberitahuan.
Cara baru yang disarankan — sampai 5 endpoint dengan secret masing-masing —
ada di halaman <a href="/settings/webhook"><b>Webhook</b></a>. Alamat server Anda yang diberi tahu setiap pembayaran lunas.
Bila Anda memakai endpoint webhook di halaman Webhook, dua kolom
ini boleh dikosongkan.</p>
<label for="f-webhook_url">URL Webhook lama</label>
<input id="f-webhook_url" name="webhook_url" maxlength="2048" value="{esc(merchant['webhook_url'])}" placeholder="https://pos.example.id/webhook">
<label for="f-webhook_secret">Secret Webhook lama</label><div class="secret-row"><input id="f-webhook_secret" name="webhook_secret" type="password" maxlength="256" autocomplete="off" value="{esc(merchant['webhook_secret'])}"><button type="button" class="ghost" onclick="qrisToggleSecret(this)" aria-pressed="false">Lihat</button></div>
<h3>Notifikasi ke Anda</h3>
<p class="muted">Kabar pembayaran lunas dan HP listener offline dikirim ke
Telegram/Discord/Slack Anda. Kosongkan bila tidak perlu. Untuk Telegram:
buat bot lewat @BotFather untuk mendapat token, lalu kirim pesan ke bot itu
dan ambil Chat ID Anda (mis. lewat @userinfobot).</p>
<label for="f-telegram_bot_token">Token Bot Telegram</label><div class="secret-row"><input id="f-telegram_bot_token" name="telegram_bot_token" type="password" maxlength="256" autocomplete="off" value="{esc(merchant['telegram_bot_token'])}" placeholder="123456:ABC-DEF…"><button type="button" class="ghost" onclick="qrisToggleSecret(this)" aria-pressed="false">Lihat</button></div>
<label for="f-telegram_chat_id">Chat ID Telegram</label><input id="f-telegram_chat_id" name="telegram_chat_id" maxlength="32" value="{esc(merchant['telegram_chat_id'])}" placeholder="123456789">
<label for="f-discord_webhook_url">URL Webhook Discord</label><input id="f-discord_webhook_url" name="discord_webhook_url" maxlength="2048" value="{esc(merchant['discord_webhook_url'])}" placeholder="https://discord.com/api/webhooks/123456/abcdef">
<label for="f-slack_webhook_url">URL Webhook Slack</label><input id="f-slack_webhook_url" name="slack_webhook_url" maxlength="2048" value="{esc(merchant['slack_webhook_url'])}" placeholder="https://hooks.slack.com/services/T000/B000/xxxx">
<h3>Tampilan &amp; perilaku</h3>
<label for="f-brand_color">Warna merek halaman bayar</label><input id="f-brand_color" name="brand_color" type="color" value="{esc(merchant['brand_color'] or '#1d4ed8')}">
<p class="muted">Warna tombol di halaman bayar yang dilihat pembeli.</p>
<label for="f-brand_logo">URL logo (opsional)</label><input id="f-brand_logo" name="brand_logo" maxlength="2048" value="{esc(merchant['brand_logo'])}">
<p class="muted">Alamat gambar logo toko Anda (https://…), tampil di halaman bayar.</p>
<label for="f-qris_strategy">Strategi pemilihan QRIS</label>
<select id="f-qris_strategy" name="qris_strategy">
<option value="first" {'selected' if merchant['qris_strategy'] != 'round_robin' else ''}>QRIS pertama selalu</option>
<option value="round_robin" {'selected' if merchant['qris_strategy'] == 'round_robin' else ''}>Bergiliran (round-robin)</option>
</select>
<p class="muted">Hanya berpengaruh bila Anda punya lebih dari satu QRIS:
"bergiliran" membagi tagihan ke semua QRIS secara bergantian.</p>
<label for="f-extra_packages">Paket aplikasi merchant tambahan (lanjutan, pisah koma)</label>
<input id="f-extra_packages" name="extra_packages" maxlength="1024" value="{esc(merchant['extra_packages'])}" placeholder="com.contoh.ewallet">
<p class="muted">Nama paket (package name) aplikasi e-wallet lain yang
notifikasinya ingin dipantau HP listener, di luar aplikasi bawaan.</p>
<button type="submit">Simpan</button></form>
<p class="warn">Tombol tes di bawah memakai nilai yang <b>sudah tersimpan</b>.
Bila Anda baru mengubah token/URL di atas, klik <b>Simpan</b> dulu, baru tes.</p>
<p class="muted">Tes notifikasi:</p>
<form method="post" action="/settings/notify-test" style="display:inline">{csrf_input(session)}
<input type="hidden" name="channel" value="telegram"><button class="ghost" type="submit">Tes Telegram</button></form>
<form method="post" action="/settings/notify-test" style="display:inline">{csrf_input(session)}
<input type="hidden" name="channel" value="discord"><button class="ghost" type="submit">Tes Discord</button></form>
<form method="post" action="/settings/notify-test" style="display:inline">{csrf_input(session)}
<input type="hidden" name="channel" value="slack"><button class="ghost" type="submit">Tes Slack</button></form></div>"""
    cards["api-key"] = f"""<div class="card" id="api-key">{_flash("api-key")}{new_main_key_html}
<p class="muted">API key adalah kata sandi untuk program lain (panel, website,
aplikasi) agar bisa membuat tagihan dan mengecek pembayaran lewat API.
Jangan bagikan ke siapa pun. Bila Anda tidak memakai API, abaikan bagian ini.</p>
<p><code>{esc(_masked(merchant, "api_key_prefix", "api_key_last4", "api_key"))}</code></p>
<p class="muted">Terakhir dipakai: {_last_used(_col(merchant, "api_key_last_used_at"))}</p>
{("<p class='warn'>Key lama masih berlaku s.d. " + ts(_col(merchant, "api_key_prev_expires")) + " (masa tenggang rotasi 24 jam).</p>") if (_col(merchant, "api_key_prev_expires") or 0) > now_ms_tpl else ""}
<p class="muted">Demi keamanan, key disimpan sebagai hash dan hanya ditampilkan
sekali saat dibuat atau dibuat ulang — server tidak bisa menampilkannya lagi.
Bila key hilang, buat ulang. Kirim sebagai header <code>X-API-Key</code> atau
<code>Authorization: Bearer</code> ke API v2. Lihat menu Dokumentasi API.</p>
<form method="post" action="/settings/api-key" onsubmit="return confirm('Buat ulang API key utama? Key baru ditampilkan sekali — simpan segera. Key lama tetap berlaku 24 jam agar sistem Anda sempat diganti.')">{csrf_input(session)}
<button class="ghost" type="submit">Buat ulang API key utama</button></form></div>"""
    cards["api-keys"] = f"""<div class="card" id="api-keys">{_flash("api-keys")}{new_key_html}
<p class="muted">Buat key terpisah untuk tiap sistem agar bisa dicabut satu-satu
tanpa mengganggu yang lain. <b>Scope</b> = izin yang dimiliki key.
<b>Mode uji (test)</b> membuat tagihan pura-pura yang tidak bisa dibayar uang
sungguhan — untuk mencoba integrasi dengan aman.</p>
<table><tr><th scope="col">Nama</th><th scope="col">Key</th><th scope="col">Mode</th><th scope="col">Scope</th><th scope="col">Terakhir dipakai</th><th scope="col">Kedaluwarsa</th><th scope="col">Status</th><th scope="col"></th></tr>{key_rows}</table>
<form method="post" action="/settings/api-keys">{csrf_input(session)}
<label for="f-name-3">Nama key</label><input id="f-name-3" name="name" maxlength="100" placeholder="Panel SMM / Uji coba">
<label for="f-mode">Mode</label><select id="f-mode" name="mode"><option value="live">live (sungguhan)</option>
<option value="test">test (mode uji, tanpa uang sungguhan)</option></select>
<label for="f-expires">Masa berlaku</label><select id="f-expires" name="expires">
<option value="">Tanpa kedaluwarsa</option>
<option value="30">30 hari</option>
<option value="90">90 hari</option>
<option value="365">1 tahun</option></select>
<p class="muted">Key yang kedaluwarsa otomatis ditolak API. Rotasi membuat
key baru dengan izin yang sama; key lama tetap berlaku 24 jam.</p>
<fieldset><legend>Scope (izin)</legend>
<label class='check'><input type='checkbox' name='scopes' value='invoices:read' checked style='width:auto'> Melihat tagihan (invoices:read)</label>
<label class='check'><input type='checkbox' name='scopes' value='invoices:write' checked style='width:auto'> Membuat &amp; membatalkan tagihan (invoices:write)</label>
<label class='check'><input type='checkbox' name='scopes' value='events:read' checked style='width:auto'> Membaca event pembayaran (events:read)</label>
</fieldset>
<fieldset><legend>Batasi ke QRIS (kosongkan = semua)</legend>{qris_opts}</fieldset>
<button type="submit">Buat API key</button></form></div>"""
    cards["webhook"] = f"""<div class="card" id="webhook">{_flash("webhook")}{new_secret_html}
<p class="muted">Alamat server Anda yang menerima pemberitahuan otomatis
setiap pembayaran lunas/berubah status. Setiap endpoint punya secret sendiri
untuk memastikan pemberitahuan benar-benar dari server ini.</p>
<table><tr><th scope="col">URL</th><th scope="col">Event</th><th scope="col">Secret</th><th scope="col"></th></tr>{ep_rows}</table>
<form method="post" action="/settings/webhook-endpoints">{csrf_input(session)}
<label for="f-url">URL (HTTPS)</label><input id="f-url" name="url" required maxlength="2048" placeholder="https://panel.example.id/webhook">
<label for="f-events">Event (pisah koma, atau * untuk semua)</label>
<input id="f-events" name="events" value="*" maxlength="255" placeholder="payment.paid,payment.expired">
<p class="muted">Event yang sah: <code>payment.paid</code> (lunas),
<code>payment.expired</code> (kedaluwarsa), <code>payment.cancelled</code>
(dibatalkan), <code>payment.unmatched</code> (pembayaran tak cocok),
<code>device.online</code> / <code>device.offline</code> (HP listener
tersambung/terputus).</p>
<button type="submit">Tambah endpoint</button></form>
<p class="muted">Format Standard Webhooks: header <code>webhook-id</code>,
<code>webhook-timestamp</code>, <code>webhook-signature</code>. Rotasi secret:
secret lama tetap berlaku 24 jam. Riwayat pengiriman di menu Log Webhook.</p></div>"""
    cards["akun"] = f"""<div class="card" id="akun">{_flash("akun")}
<p>Anda masuk sebagai <b>{esc(merchant['name'])}</b>
({esc(merchant['email'])}).</p>
<h3>Ganti kata sandi</h3>
<p class="muted">Mengganti kata sandi akan mengeluarkan sesi dashboard di
perangkat lain. HP listener dan tagihan Anda tidak terpengaruh.</p>
<form method="post" action="/settings/password">{csrf_input(session)}
<label for="f-old_password">Kata sandi lama</label>
<input id="f-old_password" name="old_password" type="password" autocomplete="current-password" required>
<label for="f-new_password">Kata sandi baru (minimal 8 karakter)</label>
<input id="f-new_password" name="new_password" type="password" autocomplete="new-password" required minlength="8" maxlength="256">
<label for="f-new_password2">Ulangi kata sandi baru</label>
<input id="f-new_password2" name="new_password2" type="password" autocomplete="new-password" required minlength="8" maxlength="256">
<button type="submit">Ganti kata sandi</button></form>
<h3>Keluar</h3>
<p class="muted">Keluar dari dashboard di perangkat ini. HP listener dan
tagihan Anda tidak terpengaruh.</p>
<form method="post" action="/logout" onsubmit="return confirm('Keluar dari dashboard?')">{csrf_input(session)}
<button class="danger" type="submit">{_ICON_LOGOUT}Keluar</button></form></div>"""
    titles = {"profil": "Profil Toko", "api-key": "API Key utama",
              "api-keys": "API Key tambahan", "webhook": "Webhook",
              "akun": "Akun & Keluar"}
    body = (f"<p class='muted'><a href='/settings'>← Pengaturan</a></p>"
            f"<h2>{titles[section]}</h2>" + cards[section])
    if section == "profil":
        body += _SETTINGS_DIRTY_JS
    return layout(titles[section], session, body)


def webhook_diagnosis(row) -> str:
    if row["status"] == "delivered":
        return "Terkirim"
    code = row["status_code"] or 0
    error = row["error"] or ""
    if code == 403:
        return "403: kemungkinan WAF/Cloudflare — buat skip rule untuk User-Agent QRISTrack-Webhooks"
    if code == 419:
        return "419: CSRF Laravel — kecualikan route webhook dari VerifyCsrfToken"
    if 300 <= code < 400:
        return "Redirect tidak diikuti — pakai URL akhir"
    if code == 404:
        return "404: URL webhook tidak ditemukan"
    if code >= 500:
        return f"Server penerima error ({code})"
    if code == 0:
        low = error.lower()
        if "timed out" in low or "timeout" in low:
            return "Timeout 15 detik — jawab 2xx dulu, proses belakangan"
        if "ssl" in low or "certificate" in low:
            return "TLS error — perbaiki sertifikat HTTPS server penerima"
        if error:
            return error
        return "Gagal terhubung"
    return f"HTTP {code}"


def webhook_log_page(session, deliveries: list, page: int = 1,
                     has_next: bool = False) -> str:
    rows = "".join(
        f"<tr><td>{ts(d['created_at'])}</td><td>{esc(d['event_type'])}</td>"
        f"<td><code>{esc(d['url'])}</code></td><td>{status_badge(d['status'])}</td>"
        f"<td>{d['attempts']}</td><td>{esc(webhook_diagnosis(d))}</td>"
        f"<td><form method='post' action='/webhooks/{d['id']}/replay' style='display:inline'>"
        f"{csrf_input(session)}<button class='ghost' type='submit'>Kirim ulang</button></form></td></tr>"
        for d in deliveries)
    body = (f"<table><tr><th scope=\"col\">Waktu</th><th scope=\"col\">Event</th>"
            f"<th scope=\"col\">URL</th><th scope=\"col\">Status</th>"
            f"<th scope=\"col\">Percobaan</th><th scope=\"col\">Diagnosis</th>"
            f"<th scope=\"col\"></th></tr>{rows}</table>"
            if rows else _empty_page(_ICON_HOOK, "pengiriman", "/webhooks")
            if page > 1 else _empty_state(
                _ICON_HOOK, "Belum ada pengiriman webhook",
                "Pengiriman akan tercatat di sini setelah Anda menambahkan "
                "endpoint webhook di Pengaturan dan ada pembayaran lunas.",
                "/settings/webhook", "Atur webhook"))
    body += _pager("/webhooks", "", page, has_next, "Halaman log webhook")
    return layout("Log Webhook", session, f"""
<div class="card"><h2>Log Pengiriman Webhook</h2>
<p class="muted">Webhook adalah pemberitahuan otomatis dari server ini ke sistem
Anda (mis. panel/website) setiap ada pembayaran lunas. Halaman ini mencatat
setiap pengiriman: berhasil atau gagal, beserta dugaan penyebabnya. Bila Anda
tidak memakai webhook, halaman ini boleh diabaikan.</p>
{body}
<p class="muted">Percobaan ulang otomatis: 1 mnt, 5 mnt, 30 mnt, 2 jam, 5 jam,
10 jam, 24 jam, 48 jam.</p></div>""")


def _text_on(bg_hex: str) -> str:
    """Pilih warna teks hitam/putih yang kontras di atas warna merek merchant."""
    try:
        h = bg_hex.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

        def lin(c):
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
        # Ambang 0,183: kasus terburuk adalah teks putih tepat di bawah
        # ambang (luminansi 0,183) dengan rasio 1,05/0,233 ≈ 4,51:1 — tetap
        # lolos AA (≥4,5). Teks hitam di atas ambang selalu lebih tinggi.
        return "#000000" if lum > 0.183 else "#ffffff"
    except Exception:
        return "#ffffff"


def pay_page(inv: dict, merchant_name: str, brand_color: str = "#1d4ed8",
             brand_logo: str = "") -> str:
    status = inv["status"]
    if status == "paid":
        body = (f"<p class='ok' style='font-size:20px'>{_ICON_CHECK} "
                f"Pembayaran diterima. Terima kasih!</p>")
    elif status == "expired":
        body = "<p class='err'>Tagihan sudah kedaluwarsa. Minta QR baru ke penjual.</p>"
    elif status == "cancelled":
        body = "<p class='err'>Tagihan dibatalkan.</p>"
    else:
        body = f"""<div class="qr" id="qr"></div>
<noscript><p class='err'>JavaScript nonaktif, jadi kode QR tidak bisa
digambar. Salin teks QRIS berikut dan tempelkan ke aplikasi pembayaran
Anda bila tersedia menu bayar dengan kode/salin-tempel, atau aktifkan
JavaScript lalu muat ulang halaman ini:</p>
<p><code style='word-break:break-all'>{esc(inv['qrString'])}</code></p></noscript>
<p class="muted">Pindai dengan aplikasi pembayaran apa pun (GoPay, DANA, OVO, m-banking).</p>
<p class="pay-wait"><span class="dot" aria-hidden="true"></span>Menunggu pembayaran — halaman ini berubah sendiri saat lunas.</p>
<script src="/static/qrcode.js"></script>
<script>
var qr = qrcode(0, 'M'); qr.addData({js_str(inv['qrString'])}); qr.make();
document.getElementById('qr').innerHTML = qr.createSvgTag({{cellSize:5, margin:8, scalable:true}});
(function(){{var el=document.getElementById('pay-count');if(!el)return;
var exp=Number(el.getAttribute('data-exp'));
function tick(){{var s=Math.max(0,Math.round((exp-Date.now())/1000));
if(s<=0){{el.textContent='kedaluwarsa';location.reload();return}}
var m=Math.floor(s/60),r=s%60;
el.textContent='berlaku '+m+':'+(r<10?'0':'')+r+' lagi';}}
tick();setInterval(tick,1000);}})();
</script>""" + _poll_script({inv["id"]: status}, f"/pay/{inv['id']}?format=json")
    test_banner = ("<p class='err'><b>MODE UJI</b> — QR ini tidak bisa dibayar "
                   "dengan uang sungguhan.</p>") if not inv["livemode"] else ""
    logo = (f"<img src='{esc(brand_logo)}' alt='Logo {esc(merchant_name)}' "
            f"style='max-height:64px'>") if brand_logo else ""
    count_html = (f" · <span class='pay-count' id='pay-count' "
                  f"data-exp='{int(inv['expiresAt'] or 0)}'></span>"
                  if status == "pending" and inv.get("expiresAt") else "")
    # Status final (lunas/kedaluwarsa/dibatalkan) tidak lagi menampilkan
    # "Berlaku s.d." — tanggal yang sudah lewat di samping status final
    # hanya membingungkan pembeli yang membuka lagi tautannya.
    valid_html = (f" · Berlaku s.d. {ts(inv['expiresAt'])}{count_html}"
                  if status == "pending" else "")
    return f"""<!doctype html><html lang='id'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'>{_FAVICON}
<title>Pembayaran — {esc(merchant_name)}</title>{_THEME_SCRIPT}<style>{CSS}
button,.btn{{background:{esc(brand_color)};color:{_text_on(brand_color)}}}</style></head>
<body><a class='skip' href='#konten'>Lewati ke konten</a>
<main id="konten" style="max-width:480px"><h1 class='sr-only'>Pembayaran — {esc(merchant_name)}</h1>
<div style="text-align:right">{_THEME_BUTTON}</div><div class="card" style="text-align:center">
{logo}<h2>{esc(merchant_name)}</h2>{test_banner}
<p>{esc(inv['description'] or 'Pembayaran QRIS')}</p>
<p style="font-size:28px"><b>{rp(inv['payable'])}</b></p>
<p>Status: {status_badge(status)}{valid_html}</p>
{body}
</div></main></body></html>"""


def links_page(session, links: list, base_url: str, error: str = "",
               page: int = 1, has_next: bool = False) -> str:
    rows = ""
    for link in links:
        state = active_badge(link["active"])
        amount = rp(link["fixed_amount"]) if link["fixed_amount"] else "Diisi pembeli"
        rows += (
            f"<tr><td>{esc(link['title'])}</td>"
            f"<td><a href='{esc(base_url)}/l/{esc(link['slug'])}' target='_blank' rel='noopener'><code>{esc(base_url)}/l/{esc(link['slug'])}</code></a> "
            f"<button type='button' class='ghost' onclick=\"qrisCopy({js_str(base_url + '/l/' + link['slug'])},this)\">Salin</button></td>"
            f"<td>{amount}</td><td>{state}</td><td>"
            f"<form method='post' action='/links/{link['id']}/toggle' style='display:inline'>"
            f"{csrf_input(session)}<button class='ghost' type='submit'>"
            f"{'Nonaktifkan' if link['active'] else 'Aktifkan'}</button></form> "
            f"<form method='post' action='/links/{link['id']}/delete' style='display:inline' "
            f"onsubmit=\"return confirm('Hapus link bayar ini? Tautan yang sudah dibagikan tidak akan berfungsi lagi.')\">"
            f"{csrf_input(session)}<button class='danger' type='submit'>Hapus</button></form>"
            f"</td></tr>")
    body = (f"<table><tr><th scope=\"col\">Judul</th><th scope=\"col\">URL</th>"
            f"<th scope=\"col\">Nominal</th><th scope=\"col\">Status</th>"
            f"<th scope=\"col\"></th></tr>{rows}</table>"
            if rows else _empty_page(_ICON_LINK, "link bayar", "/links")
            if page > 1 else _empty_state(
                _ICON_LINK, "Belum ada link bayar",
                "Buat link pertama Anda di formulir bawah, lalu bagikan tautannya "
                "di WhatsApp atau media sosial — pembeli tinggal membuka dan membayar."))
    body += _pager("/links", "", page, has_next, "Halaman link bayar")
    return layout("Link Bayar", session, f"""
<div class="card"><h2>Link Bayar</h2>{flash(error)}
<p class="muted">Link bayar adalah tautan yang bisa Anda bagikan di WhatsApp,
Instagram, atau media sosial. Pembeli membuka tautan, mengisi nominal
(atau nominal tetap dari Anda), lalu membayar lewat QRIS — tanpa perlu
website atau aplikasi. Cocok untuk donasi, jasa, atau jualan sederhana.</p>
{body}</div>
<div class="card"><h3>Buat Link Bayar</h3>
<form method="post" action="/links">{csrf_input(session)}
<label for="f-title">Judul</label><input id="f-title" name="title" required maxlength="255" placeholder="Donasi / Jasa desain / Produk X">
<label for="f-slug">Slug URL (huruf kecil, angka, strip)</label><input id="f-slug" name="slug" required maxlength="64" placeholder="donasi">
<p class="muted">Bagian akhir alamat link Anda, mis. slug "donasi" menjadi
<code>{esc(base_url)}/l/donasi</code>. Pilih yang singkat dan mudah diingat.</p>
<label for="f-fixed_amount">Nominal tetap (kosongkan bila pembeli mengisi sendiri)</label>
<input id="f-fixed_amount" class="amount-input" name="fixed_amount" type="text" inputmode="numeric" maxlength="19" placeholder="50.000">
<label for="f-description-2">Deskripsi</label><input id="f-description-2" name="description" maxlength="500">
<button type="submit">Buat link</button></form></div>""" + _AMOUNT_JS)


def payment_link_page(link, merchant_name: str, brand_color: str,
                      brand_logo: str, error: str = "", amount: str = "",
                      note: str = "") -> str:
    logo = (f"<img src='{esc(brand_logo)}' alt='Logo {esc(merchant_name)}' "
            f"style='max-height:64px'>") if brand_logo else ""
    amount_field = ""
    if link["fixed_amount"]:
        amount_field = f"<p style='font-size:28px'><b>{rp(link['fixed_amount'])}</b></p>"
    else:
        amount_field = ("<label for='f-amount'>Nominal (rupiah)</label>"
                        "<input id='f-amount' class='amount-input' name='amount' type='text' inputmode='numeric' required maxlength='19' "
                        f"value='{esc(amount)}' placeholder='50.000'>")
    return f"""<!doctype html><html lang='id'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'>{_FAVICON}
<title>{esc(link['title'])} — {esc(merchant_name)}</title>{_THEME_SCRIPT}<style>{CSS}
button{{background:{esc(brand_color)};color:{_text_on(brand_color)}}}</style></head>
<body><a class='skip' href='#konten'>Lewati ke konten</a>
<main id="konten" style="max-width:480px"><h1 class='sr-only'>{esc(link['title'])} — {esc(merchant_name)}</h1>
<div style="text-align:right">{_THEME_BUTTON}</div><div class="card" style="text-align:center">
{logo}<h2>{esc(link['title'])}</h2><p class="muted">{esc(merchant_name)}</p>
<p>{esc(link['description'])}</p>{flash(error)}
<form method="post" action="/l/{esc(link['slug'])}">
{amount_field}
<label for="f-note">Catatan (opsional)</label><input id="f-note" name="note" maxlength="120" value="{esc(note)}">
<button type="submit" style="width:100%">Bayar dengan QRIS</button></form>
</div></main>{_AMOUNT_JS}</body></html>"""


def parser_page(session, packages: list, patterns: dict, defaults: dict,
                test_result: str = "", error: str = "") -> str:
    rows = ""
    for pkg in packages:
        custom = patterns.get(pkg, "")
        default = " | ".join(defaults.get(pkg, [])) or "(generik)"
        rows += f"""<tr><td><code>{esc(pkg)}</code><br>
<span class='muted'>Bawaan: {esc(default)}</span></td><td>
<form method="post" action="/parser">{csrf_input(session)}
<input type="hidden" name="pkg" value="{esc(pkg)}">
<input id="pat-{esc(pkg)}" name="pattern" maxlength="300" value="{esc(custom)}" aria-label='Pola regex kustom untuk {esc(pkg)}' placeholder="Regex kustom, kosongkan = pakai bawaan">
<button class="ghost" type="submit">Simpan</button></form></td></tr>"""
    pkg_opts = "".join(f"<option value='{esc(p)}'>{esc(p)}</option>" for p in packages)
    return layout("Template Parser", session, f"""
<div class="card"><h2>Template Parser Notifikasi</h2>{flash(error)}
<div class="warn" role="note"><b>Fitur lanjutan untuk teknisi.</b> Lewati halaman
ini bila pembayaran Anda terbaca normal — Anda tidak perlu mengubah apa pun di sini.</div>
<p class="muted">Parser adalah pola teks (regex) yang dipakai server untuk
membaca nominal dari notifikasi tiap aplikasi merchant. Bila suatu aplikasi
mengubah format notifikasinya sehingga nominal tidak terbaca, polanya bisa
diperbaiki di sini — tanpa update aplikasi di HP. Pola harus punya satu grup
tangkap untuk nominal, mis. <code>sebesar Rp(\\d[\\d.]*)</code>. Gunakan alat
uji di bawah untuk memastikan pola bekerja sebelum disimpan.</p>
<table><tr><th scope="col">Aplikasi</th><th scope="col">Pola kustom</th></tr>{rows}</table></div>
<div class="card"><h3>Uji Parser</h3>
<form method="post" action="/parser/test">{csrf_input(session)}
<label for="f-pkg">Aplikasi</label><select id="f-pkg" name="pkg">{pkg_opts}</select>
<label for="f-sample">Teks notifikasi contoh</label>
<textarea id="f-sample" name="sample" rows="3" maxlength="2000" placeholder="Pembayaran diterima Rp50.123 dari …"></textarea>
<button type="submit">Uji</button></form>
{f"<p class='ok'>{esc(test_result)}</p>" if test_result else ""}</div>""")


def analytics_page(session, daily: list, conversion: float, avg_paid: int,
                   uptime: float, paid_30d: int, total_30d: int) -> str:
    return layout("Analitik", session, f"""
<div class="card"><h2>Analitik</h2>
<p class="muted">Ringkasan kinerja pembayaran Anda: berapa yang lunas, berapa
yang gagal, dan apakah HP listener selalu terhubung.</p></div>
<div class="grid">
<div class="card"><span class="stat-ico">{_ICON_CHART}</span><div class="muted">Konversi 30 hari</div><div class="stat">{conversion}%</div>
<div class="muted">{paid_30d} lunas dari {total_30d} tagihan selesai — persentase
tagihan yang berakhir dibayar (bukan kedaluwarsa/dibatalkan)</div></div>
<div class="card"><span class="stat-ico">{_ICON_WALLET}</span><div class="muted">Rata-rata transaksi lunas</div><div class="stat">{rp(avg_paid)}</div>
<div class="muted">rata-rata nilai pembayaran yang berhasil</div></div>
<div class="card"><span class="stat-ico">{_ICON_PHONE}</span><div class="muted">HP listener terhubung (24 jam)</div><div class="stat">{uptime}%</div>
<div class="muted">persentase waktu HP listener online; di bawah 90% berarti HP
sering mati/kehabisan baterai — pembayaran bisa terlambat terdeteksi</div></div>
</div>
<div class="card"><h3>Pendapatan harian 14 hari terakhir</h3>
<p class="muted">Tinggi batang = total rupiah lunas hari itu.</p>
{_revenue_chart(daily, w=1100)}</div>
<div class="card"><h3>Ekspor</h3>
<p class="muted">Unduh semua tagihan sebagai berkas CSV untuk dibuka di Excel
atau Google Sheets (mis. untuk pembukuan).</p>
<p><a class="btn" href="/invoices/export.csv">Unduh CSV tagihan</a></p></div>""")
