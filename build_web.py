# -*- coding: utf-8 -*-
"""
build_web.py — 把 ski_suits.csv / price_compare.csv 打包成单文件网页 ski_web.html

用法：python build_web.py
每次 CSV 数据更新后重跑一次即可，生成的网页无需服务器、双击就能打开。

界面方向：SNOWLINE INDEX / 雪线装备档案
「高山装备技术目录」式的编辑部数据手册：纸白底、墨黑细线、单一信号橙，
表格化逐行比价，直角构件、等宽数字、无渐变无玻璃卡片。
"""
import csv
import json
import os
import time

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "ski_web.html")


def load_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>雪线装备档案 · SNOWLINE INDEX</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{
  --paper:#EAF3F9; --paper2:#F7FBFE; --white:#FFFFFF;
  --ink:#1B2A33; --ink2:#48606E; --ink3:#8296A3;
  --line:#CFDFE9; --line2:#AEC4D2;
  --sig:#E2451B; --sig-soft:#FCEBE4;
  --sky:#2E6B91; --sky2:#5B93B5; --cardline:#C5D9E6;
  --sans:"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC",sans-serif;
  --disp:"Barlow Condensed","Arial Narrow",Impact,sans-serif;
  --mono:"IBM Plex Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace;
  --sp:clamp(20px,4vw,56px);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;color:var(--ink);font-family:var(--sans);
     font-size:14px;line-height:1.6;-webkit-font-smoothing:antialiased;
     background-color:#EAF3F9;
     background-image:
       radial-gradient(ellipse 36% 15% at 16% 10%,rgba(255,255,255,.92),rgba(255,255,255,0) 70%),
       radial-gradient(ellipse 28% 11% at 31% 17%,rgba(255,255,255,.72),rgba(255,255,255,0) 72%),
       radial-gradient(ellipse 42% 14% at 81% 8%,rgba(255,255,255,.82),rgba(255,255,255,0) 70%),
       radial-gradient(ellipse 32% 12% at 65% 29%,rgba(255,255,255,.52),rgba(255,255,255,0) 74%),
       radial-gradient(ellipse 48% 16% at 10% 61%,rgba(255,255,255,.46),rgba(255,255,255,0) 72%),
       radial-gradient(ellipse 40% 13% at 90% 76%,rgba(255,255,255,.56),rgba(255,255,255,0) 70%),
       linear-gradient(180deg,#E4EFF8 0%,#F3F9FD 40%,#EAF3F9 72%,#DFECF6 100%);
     background-attachment:fixed}
:focus-visible{outline:2px solid var(--sig);outline-offset:3px}
button,input,select{font-family:inherit;font-size:inherit;color:inherit}
button{cursor:pointer}
a{color:inherit}
::selection{background:var(--sig);color:#fff}

/* ── 顶部标识带 ── */
.topflag{height:5px;background:var(--sky);position:relative}
.topflag i{position:absolute;left:var(--sp);top:0;width:72px;height:5px;background:var(--sig)}
.masthead{border-bottom:1px solid var(--cardline);background:rgba(255,255,255,.86);
          backdrop-filter:blur(8px)}
.mast-inner{max-width:1440px;margin:0 auto;padding:0 var(--sp);height:58px;
           display:flex;align-items:center;justify-content:space-between;gap:16px}
.brand{display:flex;align-items:center;gap:11px;white-space:nowrap}
.brand .bm{width:11px;height:11px;background:var(--sig);transform:rotate(45deg)}
.brand b{font-family:var(--disp);font-size:23px;letter-spacing:.16em;font-weight:700}
.brand .cn{font-size:12px;color:var(--ink3);letter-spacing:.1em;border-left:1px solid var(--line2);padding-left:11px}
.mast-meta{display:flex;align-items:center;gap:14px;font-family:var(--mono);font-size:10px;
           letter-spacing:.12em;color:var(--ink2);text-transform:uppercase;white-space:nowrap}
.mast-meta .slash{color:var(--line2)}
.status{display:flex;align-items:center;gap:7px}
.status i{width:6px;height:6px;border-radius:50%;background:var(--sig)}
.mast-ask{font-family:var(--mono);font-size:10px;letter-spacing:.1em;text-decoration:none;
          border:1px solid var(--ink);padding:5px 10px;white-space:nowrap}
.mast-ask:hover{background:var(--ink);color:var(--paper2)}

.shell{max-width:1440px;margin:0 auto;padding:26px var(--sp) 76px;
       display:flex;flex-direction:column;gap:22px}

/* ── 板块卡片：从天空上浮起的档案纸 ── */
.panel{background:rgba(255,255,255,.93);border:1px solid var(--cardline);
       box-shadow:0 1px 0 rgba(46,107,145,.06),0 10px 28px rgba(46,107,145,.09);
       padding:0 clamp(18px,2.4vw,30px)}
.sh{display:flex;align-items:center;gap:12px;margin:0 calc(-1 * clamp(18px,2.4vw,30px));
    padding:11px clamp(18px,2.4vw,30px);border-bottom:1px solid var(--cardline);
    background:linear-gradient(180deg,rgba(228,240,249,.7),rgba(238,247,253,.35))}
.sh-no{font-family:var(--disp);font-size:15px;font-weight:700;letter-spacing:.05em;
       color:#fff;background:var(--sky);padding:2px 9px;line-height:1.3}
.sh-cn{font-size:12.5px;font-weight:600;letter-spacing:.12em}
.sh-en{font-family:var(--mono);font-size:9px;letter-spacing:.15em;color:var(--ink3);
       text-transform:uppercase}
.sh-rule{flex:1;height:1px;background:var(--cardline);min-width:12px}
.sh-x{font-family:var(--mono);font-size:9px;letter-spacing:.1em;color:var(--sky2);
      text-transform:uppercase;white-space:nowrap}

/* ── 封面式标题区 ── */
.hero{padding:clamp(30px,4vw,54px) 0 clamp(24px,3vw,38px);
      display:grid;grid-template-columns:minmax(0,1fr) 220px;gap:40px;align-items:end}
.kicker{font-family:var(--mono);font-size:10.5px;letter-spacing:.18em;
        color:var(--ink2);text-transform:uppercase;margin:0 0 20px}
.hero h1{font-family:var(--disp);font-size:clamp(38px,9vw,130px);line-height:.84;
         letter-spacing:-.018em;font-weight:700;margin:0;text-transform:uppercase;white-space:nowrap}
.hero h1 em{font-style:normal;color:var(--sig)}
.hero h1 .slash{color:var(--line2);font-weight:500}
.hero-sub{display:flex;align-items:flex-end;gap:28px;margin-top:28px;flex-wrap:wrap}
.hero-sub .cn{font-size:19px;font-weight:600;letter-spacing:.05em;white-space:nowrap}
.hero-sub p{margin:0;max-width:540px;font-size:12.5px;line-height:1.85;color:var(--ink2)}
.hero-side{border-left:1px solid var(--line);padding-left:24px}
.hero-side .big{font-family:var(--disp);font-size:82px;line-height:.86;font-weight:700;
                font-variant-numeric:tabular-nums}
.hero-side .lbl{font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;
                color:var(--ink3);text-transform:uppercase;margin-top:10px}
.hero-side .note{font-size:11.5px;color:var(--ink3);line-height:1.75;margin-top:18px}

/* ── 数据说明条 ── */
.datanote{display:grid;grid-template-columns:104px minmax(0,1fr);gap:20px;
          padding:16px 0;align-items:start}
.dn-tag{font-family:var(--mono);font-size:9.5px;letter-spacing:.12em;color:var(--sig);
        text-transform:uppercase;border:1px solid var(--sig);padding:4px 7px;justify-self:start;white-space:nowrap}
.datanote p{margin:0;font-size:12px;line-height:1.8;color:var(--ink2);max-width:1000px}
.datanote strong{color:var(--ink);font-weight:600}

/* ── 概览数字 ── */
.stats{display:grid;grid-template-columns:repeat(5,1fr)}
.stat{padding:20px 18px 22px;border-right:1px solid var(--line);display:flex;flex-direction:column;gap:2px}
.stat:first-child{padding-left:0}
.stat:last-child{border-right:0}
.stat-k{font-family:var(--mono);font-size:9.5px;letter-spacing:.14em;color:var(--ink3);text-transform:uppercase}
.stat-v{font-family:var(--disp);font-size:42px;line-height:1;font-weight:700;font-variant-numeric:tabular-nums}
.stat-v.hl{color:var(--sig)}
.stat-v.date{font-family:var(--mono);font-size:14px;font-weight:500;letter-spacing:0;padding-top:12px}
.stat-u{font-size:10.5px;color:var(--ink3)}

/* ── 导购问答条 ── */
.ask{padding:24px 0 28px;display:grid;grid-template-columns:240px minmax(0,1fr);gap:36px}
.ask-head .k{font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;
             color:var(--sig);text-transform:uppercase}
.ask-head h2{font-family:var(--disp);font-size:38px;line-height:1;font-weight:700;
             letter-spacing:.02em;margin:10px 0 12px}
.ask-head p{margin:0;font-size:11.5px;line-height:1.8;color:var(--ink2)}
.ask-head p b{font-family:var(--mono);font-size:10.5px;font-weight:500;color:var(--ink)}
.ask-main{min-width:0}
.ask-form{display:flex;border:1px solid var(--ink)}
.ask-form input{flex:1;min-width:0;border:0;background:var(--paper2);
                padding:12px 14px;font-size:13px;outline:none;border-radius:0}
.ask-form input:focus{box-shadow:inset 0 0 0 2px var(--sig)}
.ask-form button{border:0;border-left:1px solid var(--ink);background:var(--ink);
                 color:var(--paper2);padding:0 22px;font-size:12px;letter-spacing:.06em;white-space:nowrap}
.ask-form button:hover{background:var(--sig)}
.ask-quick{display:flex;flex-wrap:wrap;gap:6px;margin-top:11px;align-items:center}
.ask-quick .ql{font-family:var(--mono);font-size:9.5px;letter-spacing:.12em;color:var(--ink3);margin-right:3px}
.qbtn{border:1px solid var(--line2);background:transparent;padding:3px 9px;font-size:11px;color:var(--ink2)}
.qbtn:hover{border-color:var(--sig);color:var(--sig)}
.ask-answer{margin-top:18px;border:1px solid var(--line);background:var(--paper2);padding:16px 18px}
.ask-answer[hidden]{display:none}
.aa-top{display:flex;justify-content:space-between;gap:12px;align-items:baseline}
.aa-q{font-size:12.5px;font-weight:600}
.aa-q::before{content:"你 › ";font-family:var(--mono);color:var(--sig);font-size:10px;letter-spacing:.1em}
.aa-clear{border:0;background:none;font-size:10.5px;color:var(--ink3);text-decoration:underline;text-underline-offset:3px}
.aa-cond{display:flex;flex-wrap:wrap;gap:6px;margin:11px 0 13px;align-items:center}
.aa-cond .cl{font-family:var(--mono);font-size:9.5px;letter-spacing:.12em;color:var(--ink3)}
.aa-cond .ct{font-family:var(--mono);font-size:10px;border:1px solid var(--line2);padding:2px 7px;background:var(--white)}
.aa-res{border-top:1px solid var(--line)}
.aa-item{display:flex;justify-content:space-between;gap:14px;align-items:center;
         padding:9px 0;border-bottom:1px solid var(--line)}
.aa-item .nm{font-size:12px;line-height:1.5;min-width:0}
.aa-item .pv{font-family:var(--mono);font-size:14px;font-weight:600;white-space:nowrap}
.aa-item button{border:0;background:none;font-size:11px;color:var(--ink2);
                text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.aa-item button:hover{color:var(--sig)}
.aa-plats{display:flex;gap:10px;font-family:var(--mono);font-size:10px;
          color:var(--ink3);flex-wrap:wrap;margin-top:3px}
.aa-plats .hit{color:var(--sig);font-weight:600}
.aa-note{font-size:11px;color:var(--ink3);line-height:1.8;margin-top:12px}
.aa-eg{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.aa-foot{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:14px;flex-wrap:wrap}
.aa-apply{border:1px solid var(--ink);background:transparent;padding:7px 14px;font-size:11.5px}
.aa-apply:hover{background:var(--ink);color:var(--paper2)}
.aa-src{font-family:var(--mono);font-size:9px;letter-spacing:.1em;color:var(--ink3);text-transform:uppercase}
.aa-mode{font-family:var(--mono);font-size:9px;letter-spacing:.1em;color:var(--ink3);text-transform:uppercase;padding:2px 7px;border:1px solid var(--line2)}
.aa-mode.llm{color:var(--sig);border-color:var(--sig)}
.aa-think{font-family:var(--mono);font-size:10.5px;letter-spacing:.08em;color:var(--ink3);padding:10px 0 2px}
.aa-think::before{content:"●";color:var(--sig);margin-right:8px;animation:aaPulse 1.1s ease-in-out infinite}
@keyframes aaPulse{50%{opacity:.2}}
.aa-md{font-size:12.5px;line-height:1.95;color:var(--ink)}
.aa-md p{margin:0 0 9px}.aa-md p:last-child{margin-bottom:0}
.aa-md ul{margin:5px 0 10px;padding-left:18px}.aa-md li{margin:2px 0}
.aa-md h3{font-size:12.5px;margin:12px 0 5px;font-weight:600}
.aa-md strong{font-weight:600;color:var(--sig)}
.aa-md code{font-family:var(--mono);font-size:11px;background:var(--line);padding:1px 4px}
.aa-tbl{margin:8px 0 12px;overflow-x:auto;border:1px solid var(--line)}
.aa-tbl table{border-collapse:collapse;width:100%;font-size:11.5px;line-height:1.6}
.aa-tbl th,.aa-tbl td{padding:6px 9px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
.aa-tbl th{background:var(--line);font-weight:600;color:var(--ink);white-space:nowrap}
.aa-tbl tr:last-child td{border-bottom:0}
.aa-tbl td:first-child{color:var(--ink3);white-space:nowrap}
.aa-fallback{font-size:11px;color:var(--sig);line-height:1.7;margin-top:12px;border-left:2px solid var(--sig);padding-left:9px}

/* ── 真人试穿板块 ── */
.fit{display:grid;grid-template-columns:minmax(260px,340px) minmax(0,1fr);gap:clamp(22px,3vw,42px);align-items:start}
.fit-side{min-width:0}
.fit-kicker{font-family:var(--mono);font-size:9px;letter-spacing:.18em;color:var(--sky2);text-transform:uppercase}
.fit h2{font-size:clamp(20px,2.2vw,30px);line-height:1.25;margin:10px 0 12px;letter-spacing:-.01em}
.fit h2 em{font-style:normal;color:var(--sig)}
.fit-lead{font-size:12px;line-height:1.85;color:var(--ink2);margin:0 0 20px}
.fit-field{margin-bottom:16px}
.fit-field>label,.fit-label{display:block;font-family:var(--mono);font-size:9.5px;letter-spacing:.14em;
  color:var(--ink3);text-transform:uppercase;margin-bottom:8px}
.fit-file{position:relative;display:flex;align-items:center;justify-content:center;gap:10px;
  min-height:118px;border:1px dashed var(--line2);background:rgba(231,243,250,.5);cursor:pointer;
  padding:14px;text-align:center;transition:border-color .15s}
.fit-file:hover{border-color:var(--sky2)}
.fit-file.drag{border-color:var(--sig);background:var(--sig-soft)}
.fit-file input{position:absolute;inset:0;opacity:0;cursor:pointer;width:100%;height:100%}
.fit-file .ff-ico{width:30px;height:30px;border:1px solid var(--sky2);border-radius:50%;
  display:grid;place-items:center;font-family:var(--disp);font-size:15px;color:var(--sky)}
.fit-file b{font-size:12px;font-weight:600;display:block;margin-top:7px}
.fit-file small{font-size:10px;color:var(--ink3);display:block;margin-top:3px}
.fit-preview{position:relative;margin-top:10px;border:1px solid var(--cardline);background:var(--white);padding:6px}
.fit-preview img{display:block;width:100%;max-height:180px;object-fit:contain}
.fit-preview button{position:absolute;top:-9px;right:-9px;width:22px;height:22px;border:1px solid var(--ink);
  background:var(--white);font-size:12px;line-height:1;cursor:pointer}
.fit-select,.fit-key{width:100%;border:1px solid var(--line2);background:var(--white);padding:10px 12px;
  font-size:12px;font-family:var(--sans);color:var(--ink);border-radius:0}
.fit-select:focus,.fit-key:focus{outline:2px solid var(--sky2);outline-offset:1px}
.fit-modes{display:flex;gap:7px;margin-bottom:15px}
.fit-mode{flex:1;border:1px solid var(--line2);background:var(--white);padding:9px 8px;cursor:pointer;
  text-align:left;transition:all .15s}
.fit-mode b{display:block;font-size:11.5px;font-weight:600}
.fit-mode small{display:block;font-size:9.5px;color:var(--ink3);margin-top:3px;font-family:var(--mono)}
.fit-mode.on{border-color:var(--sig);background:var(--sig-soft)}
.fit-mode.on b{color:var(--sig)}
.fit-run{width:100%;border:1px solid var(--ink);background:var(--ink);color:var(--paper2);
  padding:12px;font-size:12px;font-weight:600;letter-spacing:.08em;cursor:pointer}
.fit-run:hover{background:var(--sig);border-color:var(--sig)}
.fit-run:disabled{background:var(--line2);border-color:var(--line2);cursor:not-allowed}
.fit-keyrow{display:flex;gap:6px}
.fit-keyrow button{flex:none;border:1px solid var(--sky);background:var(--white);color:var(--sky);
  padding:0 12px;font-size:11px;font-weight:600;cursor:pointer}
.fit-keyrow button:hover{background:var(--sky);color:var(--white)}
.fit-keyhint{font-size:10px;line-height:1.7;color:var(--ink3);margin-top:6px}
.fit-keyhint b{color:var(--sig)}

/* ── 模型设置弹层（大模型 + 图像模型，老师评审时只在这里粘 Key） ── */
.ask-cfg{display:inline-flex;align-items:center;gap:6px;margin-top:10px;border:1px solid var(--line2);
  background:var(--white);color:var(--sky);font-family:var(--mono);font-size:10px;letter-spacing:.1em;
  text-transform:uppercase;padding:7px 11px;cursor:pointer;transition:all .15s}
.ask-cfg:hover{border-color:var(--sky);background:var(--sky);color:var(--white)}
.sh-x-btn{background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer;
  border-bottom:1px dashed var(--line2)}
.sh-x-btn:hover{color:var(--sig);border-bottom-color:var(--sig)}
.mk{position:fixed;inset:0;z-index:80;display:flex;align-items:center;justify-content:center;padding:18px;
  background:rgba(18,36,48,.42)}
.mk[hidden]{display:none}
.mk-card{width:min(540px,100%);max-height:min(88vh,760px);overflow:auto;background:var(--paper2);
  border:1px solid var(--ink);box-shadow:10px 10px 0 rgba(27,42,51,.14);animation:mkIn 220ms var(--e-out) both}
@keyframes mkIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.mk-head{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;
  padding:18px 20px 14px;border-bottom:1px solid var(--line2)}
.mk-k{font-family:var(--mono);font-size:9px;letter-spacing:.18em;color:var(--sig);text-transform:uppercase}
.mk-head h3{margin:6px 0 0;font-size:17px;letter-spacing:-.01em}
.mk-x{border:1px solid var(--ink);background:var(--white);width:26px;height:26px;font-size:13px;
  line-height:1;cursor:pointer;flex:none}
.mk-x:hover{background:var(--ink);color:var(--white)}
.mk-body{padding:6px 20px 0}
.mk-group{padding:14px 0 10px;border-bottom:1px solid var(--line)}
.mk-group:last-child{border-bottom:0}
.mk-t{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:10px}
.mk-t b{font-size:12.5px}
.mk-t .mk-st{font-family:var(--mono);font-size:9px;letter-spacing:.08em;color:var(--ink3);text-transform:uppercase}
.mk-t .mk-st.ok{color:#2C7A4B}
.mk-row{display:grid;grid-template-columns:106px minmax(0,1fr);gap:9px;align-items:center;margin-bottom:9px}
.mk-row label{font-family:var(--mono);font-size:9.5px;letter-spacing:.1em;color:var(--ink3);text-transform:uppercase}
.mk-row input{width:100%;border:1px solid var(--line2);background:var(--white);padding:8px 10px;
  font-size:11.5px;font-family:var(--mono);color:var(--ink);border-radius:0}
.mk-row input:focus{outline:2px solid var(--sky2);outline-offset:1px}
.mk-hint{font-size:10px;line-height:1.75;color:var(--ink3);margin:4px 0 0}
.mk-hint b{color:var(--sig)}
.mk-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;
  padding:14px 20px 18px;border-top:1px solid var(--line2)}
.mk-msg{font-size:10px;line-height:1.6;color:var(--ink3)}
.mk-msg.bad{color:var(--sig)}
.mk-msg.good{color:#2C7A4B}
.mk-save{border:1px solid var(--ink);background:var(--ink);color:var(--paper2);padding:9px 18px;
  font-size:11.5px;font-weight:600;letter-spacing:.06em;cursor:pointer;flex:none}
.mk-save:hover{background:var(--sig);border-color:var(--sig)}
@media(max-width:560px){.mk-row{grid-template-columns:1fr;gap:4px}}
.fit-stage{border:1px solid var(--cardline);background:var(--white);min-height:400px;
  display:flex;flex-direction:column;align-items:center;justify-content:center;padding:26px;position:relative}
.fit-empty{text-align:center;color:var(--ink3);max-width:330px}
.fit-empty .fe-mark{font-family:var(--disp);font-size:66px;line-height:1;color:var(--cardline);letter-spacing:.02em}
.fit-empty h3{font-size:14px;color:var(--ink2);margin:12px 0 8px;font-weight:600}
.fit-empty p{font-size:11px;line-height:1.8;margin:0}
.fit-progress{text-align:center;width:100%;max-width:340px}
.fit-progress .fp-bar{height:3px;background:var(--line);overflow:hidden;margin:16px 0 12px}
.fit-progress .fp-bar i{display:block;height:100%;width:34%;background:var(--sig);
  animation:fpSlide 1.5s ease-in-out infinite}
@keyframes fpSlide{0%{transform:translateX(-100%)}100%{transform:translateX(390%)}}
.fit-progress p{font-family:var(--mono);font-size:10.5px;letter-spacing:.08em;color:var(--ink3)}
.fit-result{width:100%;text-align:center}
.fit-result img{max-width:100%;max-height:62vh;object-fit:contain;border:1px solid var(--line)}
.fit-result .fr-meta{display:flex;justify-content:space-between;align-items:center;gap:12px;
  flex-wrap:wrap;margin-top:14px;font-family:var(--mono);font-size:10px;color:var(--ink3);letter-spacing:.05em}
.fit-result .fr-dl{border:1px solid var(--ink);background:transparent;padding:8px 14px;
  font-family:var(--sans);font-size:11.5px;cursor:pointer;color:var(--ink);font-weight:600}
.fit-result .fr-dl:hover{background:var(--ink);color:var(--paper2)}
.fit-err{font-size:12px;line-height:1.8;color:var(--sig);border-left:2px solid var(--sig);
  padding-left:12px;max-width:420px}
.fit-err button{display:inline-block;margin-top:12px;border:1px solid var(--sig);background:transparent;
  color:var(--sig);padding:7px 12px;font-size:11px;cursor:pointer}

/* ── 两栏工作区 ── */
.work{display:grid;grid-template-columns:212px minmax(0,1fr)}
.filters{border-right:1px solid var(--line);padding:26px 24px 40px 0;
         position:sticky;top:0;align-self:start;max-height:100vh;overflow-y:auto}
.fhead{display:flex;justify-content:space-between;align-items:center;
       padding-bottom:13px;border-bottom:1px solid var(--ink)}
.fhead span{font-family:var(--mono);font-size:10px;letter-spacing:.16em;text-transform:uppercase;font-weight:600}
.fhead button{border:0;background:none;font-size:11px;color:var(--ink3);
              text-decoration:underline;text-underline-offset:3px;padding:2px}
.fhead button:hover{color:var(--sig)}
.fgroup{padding:15px 0;border-bottom:1px solid var(--line)}
.fgroup .glabel{display:block;font-size:11px;font-weight:600;letter-spacing:.08em;margin-bottom:10px}
.chips{display:flex;flex-wrap:wrap;gap:5px}
.chip{border:1px solid var(--line2);background:transparent;padding:4px 9px;font-size:11.5px;
      line-height:1.4;transition:background .14s,color .14s,border-color .14s}
.chip:hover{border-color:var(--ink)}
.chip[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--paper2)}
.finput{width:100%;border:1px solid var(--line2);background:var(--paper2);
        padding:7px 9px;font-size:12px;border-radius:0}
.finput:focus{border-color:var(--sig);outline:none;box-shadow:inset 0 0 0 1px var(--sig)}
.range{display:flex;align-items:center;gap:6px}
.range span{color:var(--ink3);font-size:11px}
.fnote{font-size:10.5px;color:var(--ink3);line-height:1.65;margin-top:8px}

.catalog{padding:26px 0 40px 28px;min-width:0}
.catbar{display:flex;justify-content:space-between;align-items:center;gap:16px;
        padding-bottom:14px;flex-wrap:wrap}
.catcount{font-size:12px;color:var(--ink2)}
.catcount b{font-family:var(--disp);font-size:24px;color:var(--ink);font-weight:700;margin:0 3px}
.cattools{display:flex;align-items:center;gap:20px;font-size:11.5px;color:var(--ink2);flex-wrap:wrap}
.toggle{display:flex;align-items:center;gap:8px;cursor:pointer;white-space:nowrap}
.toggle input{accent-color:var(--sig);width:14px;height:14px;margin:0}
select{border:1px solid var(--line2);background:var(--paper2);padding:5px 8px;
       font-size:11.5px;border-radius:0}
select:focus{outline:2px solid var(--sig);outline-offset:2px}

/* ── 目录表 ── */
.colhead,.row{display:grid;grid-template-columns:76px minmax(0,1.35fr) minmax(0,.95fr) minmax(0,1.25fr) 48px;gap:16px}
.colhead{padding:8px 12px;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);
         font-family:var(--mono);font-size:9px;letter-spacing:.13em;color:var(--ink3);text-transform:uppercase}
.row{padding:14px 12px;border-bottom:1px solid var(--line);align-items:center;position:relative;
     transition:background .14s}
.row:hover{background:var(--paper2)}
.thumb{width:76px;height:92px;background:#E9E8E1;border:1px solid var(--line);overflow:hidden;position:relative}
.thumb img{width:100%;height:100%;object-fit:cover;display:block;filter:saturate(.88)}
.ph{position:absolute;inset:0;display:grid;place-items:center;font-family:var(--disp);
    font-size:26px;letter-spacing:.06em;color:var(--ink3);
    background:repeating-linear-gradient(45deg,#EDECE5 0 6px,#E4E2D8 6px 12px)}
.item .bd{font-family:var(--mono);font-size:9.5px;letter-spacing:.15em;color:var(--sig);
          text-transform:uppercase;margin-bottom:5px}
.item .nm{font-size:13.5px;line-height:1.5;font-weight:600;
          display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.item .sub{font-family:var(--mono);font-size:9.5px;color:var(--ink3);margin-top:6px;letter-spacing:.05em}
.specs{display:grid;grid-template-columns:1fr 1fr;gap:7px 12px}
.sp{display:flex;flex-direction:column;gap:1px;min-width:0}
.sp-k{font-size:9.5px;color:var(--ink3);letter-spacing:.04em}
.sp-v{font-family:var(--mono);font-size:11.5px;font-variant-numeric:tabular-nums;white-space:nowrap}
.sp.na .sp-v{color:var(--line2)}
.prices{display:grid;grid-template-columns:repeat(3,1fr);border:1px solid var(--line);
        background:var(--paper2);min-height:64px}
.pc{padding:8px 7px;display:flex;flex-direction:column;justify-content:center;gap:2px;
    border-left:1px solid var(--line);min-width:0}
.pc:first-child{border-left:0}
.pc-k{font-size:9.5px;color:var(--ink3);letter-spacing:.06em;white-space:nowrap}
.pc-v{font-family:var(--mono);font-size:14px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.pc-note{font-family:var(--mono);font-size:9px;color:var(--ink3);white-space:nowrap}
.pc.best{background:var(--sig);color:#fff;border-color:var(--sig)}
.pc.best .pc-k,.pc.best .pc-note{color:rgba(255,255,255,.85)}
.pc.best .pc-v{font-size:16px}
.pc.miss{background:transparent}
.detail{width:34px;height:34px;border:1px solid var(--line2);background:transparent;
        font-size:15px;line-height:1;transition:background .14s,color .14s,border-color .14s}
.detail:hover{background:var(--ink);color:var(--paper2);border-color:var(--ink)}
.act{justify-self:end}

.empty{border:1px dashed var(--line2);padding:46px 20px;text-align:center;display:none}
.empty.show{display:block}
.empty h3{font-family:var(--disp);font-size:26px;letter-spacing:.05em;margin:0 0 6px;text-transform:uppercase}
.empty p{font-size:12.5px;color:var(--ink2);margin:0 0 18px}
.btn-solid{background:var(--ink);color:var(--paper2);border:1px solid var(--ink);padding:8px 16px;font-size:12px}
.btn-solid:hover{background:var(--sig);border-color:var(--sig)}

footer{border-top:1px solid var(--ink);padding-top:20px;margin-top:18px;
       display:grid;grid-template-columns:minmax(0,1fr) auto;gap:24px;
       font-size:11.5px;color:var(--ink3);line-height:1.85}
footer b{color:var(--ink2);font-weight:600}
.ft-meta{font-family:var(--mono);font-size:9.5px;letter-spacing:.1em;text-align:right;text-transform:uppercase;white-space:nowrap}

/* ── 详情抽屉 ── */
.scrim{position:fixed;inset:0;background:rgba(23,25,26,.42);opacity:0;pointer-events:none;
       transition:opacity .26s;z-index:60}
.scrim.open{opacity:1;pointer-events:auto}
.drawer{position:fixed;top:0;right:0;bottom:0;width:min(462px,100vw);background:var(--paper2);
        border-left:1px solid var(--ink);z-index:61;transform:translateX(102%);
        transition:transform .28s cubic-bezier(.2,.8,.2,1);overflow-y:auto}
.drawer.open{transform:none}
.drawer[hidden]{display:none}
.dhead{position:sticky;top:0;background:var(--paper2);border-bottom:1px solid var(--ink);
       padding:13px 22px;display:flex;justify-content:space-between;align-items:center;z-index:2}
.dhead span{font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--ink2)}
.dclose{width:30px;height:30px;border:1px solid var(--line2);background:transparent;font-size:15px;line-height:1}
.dclose:hover{background:var(--ink);color:var(--paper2);border-color:var(--ink)}
.dbody{padding:24px 22px 48px}
.dimg{width:100%;height:236px;background:#EEEDE6;border:1px solid var(--line);overflow:hidden;position:relative}
.dimg img{width:100%;height:100%;object-fit:contain;display:block;background:#fff}
.dbrand{font-family:var(--mono);font-size:10px;letter-spacing:.16em;color:var(--sig);
        text-transform:uppercase;margin-top:18px}
.dtitle{font-size:17px;font-weight:600;line-height:1.6;margin:7px 0 0}
.dsec{margin-top:28px}
.dsec>h3{font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;text-transform:uppercase;
        color:var(--ink3);border-bottom:1px solid var(--line);padding-bottom:8px;margin:0 0 10px;font-weight:500}
.dl{display:grid;grid-template-columns:1fr 1fr;gap:0}
.dl>div{padding:8px 0;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:8px}
.dl>div:nth-child(odd){padding-right:14px}
.dl>div:nth-child(even){padding-left:14px;border-left:1px solid var(--line)}
.dl dt{color:var(--ink3);font-size:11px;white-space:nowrap}
.dl dd{margin:0;font-family:var(--mono);font-size:11px;font-variant-numeric:tabular-nums;text-align:right}
.dl dd.na{color:var(--line2)}
.dprice{display:flex;justify-content:space-between;align-items:center;padding:11px 0;border-bottom:1px solid var(--line);gap:12px}
.dprice .pn{font-size:12.5px;font-weight:600;white-space:nowrap}
.dprice .pn small{display:block;font-weight:400;font-size:10px;color:var(--ink3);margin-top:2px}
.dprice .pv{font-family:var(--mono);font-size:21px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.dprice.best .pv{color:var(--sig)}
.dprice.miss .pv{color:var(--line2)}
.dprice .pnote{font-family:var(--mono);font-size:9px;color:var(--ink3)}
.dlink{display:inline-block;font-size:10.5px;color:var(--ink2);text-decoration:underline;
       text-underline-offset:3px;margin-top:3px}
.dlink:hover{color:var(--sig)}
.dspread{font-family:var(--mono);font-size:11px;color:var(--ink2);margin-top:12px;letter-spacing:.04em}
.dnote{background:var(--sig-soft);border-left:2px solid var(--sig);padding:12px 14px;
       font-size:11.5px;line-height:1.8;color:var(--ink2)}
.dcta{display:flex;gap:8px;margin-top:24px}
.dcta a{flex:1;text-align:center;padding:10px;font-size:12px;text-decoration:none;border:1px solid var(--ink);transition:.14s}
.dcta a.primary{background:var(--ink);color:var(--paper2)}
.dcta a.primary:hover{background:var(--sig);border-color:var(--sig)}
.dcta a.ghost:hover{background:var(--paper)}

@media(max-width:1180px){
  .colhead,.row{grid-template-columns:64px minmax(0,1.25fr) minmax(0,1.25fr) 40px;gap:12px}
  .colhead .ch-spec,.row .specs{display:none}
  .colhead .ch-price{grid-column:3}
}
@media(max-width:1040px){
  .hero{grid-template-columns:1fr;gap:22px}
  .hero-side{border-left:0;border-top:1px solid var(--line);padding:16px 0 0;display:flex;align-items:baseline;gap:18px}
  .hero-side .note{margin:0}
  .stats{grid-template-columns:repeat(3,1fr)}
  .stat:nth-child(3){border-right:0}
  .stat:nth-child(n+4){border-top:1px solid var(--line)}
  .work{grid-template-columns:180px minmax(0,1fr)}
  .catalog{padding-left:20px}
  .filters{padding-right:18px}
}
@media(max-width:760px){
  .shell{gap:14px;padding-top:14px}
  .panel{padding:0 16px}
  .sh{margin:0 -16px;padding:10px 16px;gap:9px;flex-wrap:wrap}
  .sh-en,.sh-x{display:none}
  .mast-meta .slash,.mast-meta .mm{display:none}
  .hero h1{white-space:normal}
  .hero-sub{gap:12px}
  .datanote{grid-template-columns:1fr;gap:9px}
  .stats{grid-template-columns:repeat(2,1fr)}
  .stat{border-right:1px solid var(--line);padding-left:0;border-top:1px solid var(--line)}
  .stat:nth-child(1),.stat:nth-child(2){border-top:0}
  .stat:nth-child(even){border-right:0}
  .ask{grid-template-columns:1fr;gap:14px;padding:22px 0 24px}
  .ask-head h2{font-size:30px}
  .work{display:block}
  .filters{position:static;border-right:0;border-bottom:1px solid var(--line);
           padding:18px 0 22px;max-height:none;overflow:visible}
  .fbody{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}
  .fgroup{border-bottom:1px solid var(--line)}
  .catalog{padding:20px 0 30px}
  .colhead{display:none}
  .row{grid-template-columns:64px minmax(0,1fr);
       grid-template-areas:"thumb item" "spec spec" "prices prices" "act act";
       gap:10px 12px;padding:16px 8px}
  .row:hover::before{width:2px}
  .thumb{grid-area:thumb;width:64px;height:78px}
  .item{grid-area:item}
  .row .specs{grid-area:spec;display:grid;grid-template-columns:repeat(4,1fr)}
  .prices{grid-area:prices}
  .act{grid-area:act;justify-self:stretch}
  .detail{width:100%;height:30px}
  .detail::before{content:"查看详情与比价";font-size:11px;letter-spacing:.04em;margin-right:7px}
  .fit{grid-template-columns:1fr}
  .fit-stage{min-height:320px}
  footer{grid-template-columns:1fr}
  .ft-meta{text-align:left}
}
@media(max-width:420px){
  .fbody{grid-template-columns:1fr}
  .row .specs{grid-template-columns:repeat(2,1fr)}
  .ask-form{flex-direction:column}
  .ask-form button{border-left:0;border-top:1px solid var(--ink);padding:10px}
  .brand .cn{display:none}
}
/* ── 动效层 / Motion Layer ──────────────────────────────
   性格：Premium（编辑式克制）→ 单一签名缓动 + 三档时长
   三层结构：入场（primary）· 细节（secondary）· 环境（ambient）
   所有 JS 驱动状态都挂在 .js-motion 下，脚本失效则全部可见
   ------------------------------------------------------- */
:root{--e-out:cubic-bezier(.22,1,.36,1);--e-soft:cubic-bezier(.4,0,.2,1);
      --t-fast:120ms;--t-std:260ms;--t-slow:560ms}

/* 环境层：云漂移 + 细雪（z-index:-1 → 在底色之上、内容之下） */
.sky{position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden}
.sky i{position:absolute;display:block;border-radius:50%;opacity:0;
  background:radial-gradient(closest-side,rgba(255,255,255,.92),rgba(255,255,255,0));
  filter:blur(4px);
  animation:cloudIn 2.4s var(--e-out) forwards,cloudDrift 96s linear infinite alternate}
.sky i:nth-child(1){width:54vw;height:18vw;left:-12vw;top:4vh;animation-duration:2.4s,104s}
.sky i:nth-child(2){width:38vw;height:13vw;left:56vw;top:20vh;animation-duration:2.4s,82s;animation-delay:.2s,-18s}
.sky i:nth-child(3){width:46vw;height:15vw;left:22vw;top:54vh;animation-duration:2.4s,120s;animation-delay:.36s,-46s}
.sky b{position:absolute;top:-8vh;width:3px;height:3px;border-radius:50%;
  background:rgba(255,255,255,.9);box-shadow:0 0 3px rgba(255,255,255,.55);
  animation:fall linear infinite}
@keyframes cloudIn{to{opacity:1}}
@keyframes cloudDrift{from{transform:translate3d(-2%,0,0)}to{transform:translate3d(3.5%,0,0)}}
@keyframes fall{from{transform:translate3d(0,-10vh,0)}to{transform:translate3d(2.4vw,112vh,0)}}

/* 顶栏：落位 + 橙色刻度生长 */
body.m-in .masthead{animation:dropIn 520ms var(--e-out) both}
body.m-in .topflag i{animation:tickGrow 700ms var(--e-out) 80ms both}
@keyframes dropIn{from{opacity:0;transform:translate3d(0,-10px,0)}to{opacity:1;transform:none}}
@keyframes tickGrow{from{width:0}to{width:72px}}

/* 板块卡片：上浮揭示 + 章节条划线 + 编号徽章弹入 */
.js-motion .panel{opacity:0;transform:translate3d(0,18px,0);
  transition:opacity var(--t-slow) var(--e-out),transform var(--t-slow) var(--e-out)}
.js-motion .panel.in{opacity:1;transform:none}
.js-motion .sh-rule{transform:scaleX(0);transform-origin:left center;
  transition:transform 760ms var(--e-out) 140ms}
.js-motion .panel.in .sh-rule{transform:scaleX(1)}
.js-motion .sh-no{display:inline-block;opacity:0}
.js-motion .panel.in .sh-no{animation:badgePop 460ms var(--e-out) 120ms both}
@keyframes badgePop{0%{opacity:0;transform:scale(.7)}62%{opacity:1;transform:scale(1.08)}100%{opacity:1;transform:scale(1)}}

/* 封面标题：遮罩掀起 */
.js-motion .hero .kicker,.js-motion .hero .hero-sub,.js-motion .hero .hero-side{opacity:0}
.js-motion .hero h1{opacity:0;clip-path:inset(0 0 104% 0);transform:translate3d(0,.1em,0)}
body.m-in .hero .kicker{animation:riseIn 520ms var(--e-out) 80ms both}
body.m-in .hero h1{animation:titleIn 900ms var(--e-out) 150ms both}
body.m-in .hero .hero-sub{animation:riseIn 520ms var(--e-out) 340ms both}
body.m-in .hero .hero-side{animation:riseIn 520ms var(--e-out) 440ms both}
@keyframes riseIn{from{opacity:0;transform:translate3d(0,14px,0)}to{opacity:1;transform:none}}
@keyframes titleIn{0%{opacity:0;clip-path:inset(0 0 104% 0);transform:translate3d(0,.1em,0)}
  100%{opacity:1;clip-path:inset(-18% 0 -18% 0);transform:none}}

/* 目录行：错峰入场（18ms × 14 ≈ 234ms，在 500ms 预算内）*/
.rows.anim .row{animation:rowIn 420ms var(--e-out) both;animation-delay:calc(var(--i,0) * 18ms)}
@keyframes rowIn{from{opacity:0;transform:translate3d(0,10px,0)}to{opacity:1;transform:none}}
.rows.anim .pc.best{animation:bestPop 520ms var(--e-out) both;
  animation-delay:calc(var(--i,0) * 18ms + 110ms)}
@keyframes bestPop{0%{transform:scale(.94)}58%{transform:scale(1.035)}100%{transform:scale(1)}}
.pc.best{position:relative;overflow:hidden}
.pc.best::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:linear-gradient(105deg,transparent 32%,rgba(255,255,255,.45) 50%,transparent 68%);
  transform:translateX(-130%)}
.rows.anim .pc.best::after{animation:sweep 900ms var(--e-soft) 280ms 1}
@keyframes sweep{to{transform:translateX(130%)}}

/* 行悬停：左侧橙条从中间生长（替代原瞬间出现）*/
.row::before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--sig);
  transform:scaleY(0);transition:transform var(--t-std) var(--e-out)}
.row:hover::before{transform:scaleY(1)}

/* 微交互：按压与位移 */
.detail{transition:background var(--t-fast),color var(--t-fast),border-color var(--t-fast),
  transform var(--t-fast) var(--e-soft)}
.detail:hover{transform:translate3d(1px,-1px,0)}
.detail:active{transform:scale(.92)}
.chip{transition:background var(--t-fast),color var(--t-fast),border-color var(--t-fast),
  transform var(--t-fast) var(--e-soft)}
.chip:active{transform:scale(.95)}
.chip[aria-pressed="true"]{animation:chipPop 260ms var(--e-out)}
@keyframes chipPop{0%{transform:scale(.94)}55%{transform:scale(1.04)}100%{transform:scale(1)}}
.btn-solid,.fit-run,.mast-ask,.aa-apply{transition:background var(--t-fast),color var(--t-fast),
  border-color var(--t-fast),transform var(--t-fast) var(--e-soft)}
.btn-solid:active,.fit-run:active,.aa-apply:active{transform:translateY(1px) scale(.99)}
.catcount b{display:inline-block;transform-origin:center bottom}
.catcount b.bump{animation:numBump 340ms var(--e-out)}
@keyframes numBump{0%{transform:scale(1)}40%{transform:scale(1.22);color:var(--sig)}100%{transform:scale(1)}}

/* 空状态 */
.empty.show{animation:riseIn 420ms var(--e-out) both}

/* 详情抽屉：整体略慢 + 内容错峰 */
.drawer{transition:transform 360ms var(--e-out)}
.scrim{transition:opacity 280ms var(--e-soft)}
.js-motion .drawer.open .dbody>*{animation:riseIn 440ms var(--e-out) both}
.js-motion .drawer.open .dbody>*:nth-child(1){animation-delay:60ms}
.js-motion .drawer.open .dbody>*:nth-child(2){animation-delay:96ms}
.js-motion .drawer.open .dbody>*:nth-child(3){animation-delay:132ms}
.js-motion .drawer.open .dbody>*:nth-child(4){animation-delay:168ms}
.js-motion .drawer.open .dbody>*:nth-child(5){animation-delay:204ms}
.js-motion .drawer.open .dbody>*:nth-child(6){animation-delay:240ms}
.js-motion .drawer.open .dbody>*:nth-child(7){animation-delay:276ms}
.js-motion .drawer.open .dbody>*:nth-child(n+8){animation-delay:300ms}

/* 问答回答：逐块浮现（每次 innerHTML 重建都会重播）*/
.aa-top{animation:riseIn 320ms var(--e-out) both}
.aa-cond{animation:riseIn 320ms var(--e-out) 50ms both}
.aa-md,.aa-note,.aa-res{animation:riseIn 380ms var(--e-out) 90ms both}
.aa-foot{animation:riseIn 380ms var(--e-out) 130ms both}

/* 试穿出图：从模糊到显影 */
.fit-result img{animation:develop 900ms var(--e-out) both}
@keyframes develop{0%{opacity:0;filter:blur(12px) saturate(.55);transform:scale(1.035)}
  100%{opacity:1;filter:none;transform:none}}
.fit-progress p{animation:thinkPulse 1.5s ease-in-out infinite}
@keyframes thinkPulse{50%{opacity:.45}}

@media(prefers-reduced-motion:reduce){
  *{transition-duration:.01ms!important;animation-duration:.01ms!important;scroll-behavior:auto!important}
}
__GAME_CSS__
</style>
</head>
<body>
<div class="sky" aria-hidden="true"><i></i><i></i><i></i></div>
<div class="topflag" aria-hidden="true"><i></i></div>
<header class="masthead">
  <div class="mast-inner">
    <div class="brand"><span class="bm" aria-hidden="true"></span><b>SNOWLINE</b><span class="cn">雪线装备档案</span></div>
    <div class="mast-meta">
      <span class="mm">ED. 2026/27</span><span class="slash">/</span>
      <span class="mm">LOCAL DATA INDEX</span>
      <span class="status"><i aria-hidden="true"></i>静态快照</span>
      <a class="mast-ask" href="#ask" id="askJump">问导购 ↓</a>
    </div>
  </div>
</header>

<main class="shell">
  <section class="panel">
    <div class="sh"><span class="sh-no">01</span><span class="sh-cn">装备总览</span>
      <span class="sh-en">Field Overview</span><span class="sh-rule"></span>
      <span class="sh-x">Ski equipment archive</span></div>
    <div class="hero">
    <div>
      <p class="kicker">FIELD CATALOGUE · NO. 01 · 滑雪服 / SKI SHELL</p>
      <h1>SNOWLINE <em>INDEX</em><span class="slash"> / 26</span></h1>
      <div class="hero-sub">
        <span class="cn">雪线装备档案</span>
        <p>在册滑雪服的参数与三平台报价对照。按滑行类型、品类、预算筛选，逐款核对最低价；空缺数据一律标注，不做推测填充。</p>
      </div>
    </div>
    <div class="hero-side">
      <div><div class="big" id="heroCount">—</div><div class="lbl">items on file / 款在册</div></div>
      <p class="note">运行期只读本地 CSV，不访问任何电商页面。</p>
    </div>
    </div>
  </section>

  <section class="panel">
    <div class="sh"><span class="sh-no">02</span><span class="sh-cn">数据口径</span>
      <span class="sh-en">Data Notes</span><span class="sh-rule"></span>
      <span class="sh-x">Read before comparing</span></div>
  <div class="datanote">
    <span class="dn-tag">数据说明</span>
    <p>本表为<strong>品牌级比价</strong>（同品牌同品类，非同一 SKU）。识货与京东自动化采集在本环境不可用，京东 / 拼多多报价来自慢慢买的同品牌爆料；这些链接指向<strong>报价来源页</strong>而非平台商品页。拼多多对小众雪服品牌收录极少，空缺显示「未收录」。</p>
  </div>
  </section>

  <section class="panel">
    <div class="sh"><span class="sh-no">03</span><span class="sh-cn">数据概览</span>
      <span class="sh-en">At a Glance</span><span class="sh-rule"></span>
      <span class="sh-x">Snapshot · not live</span></div>
  <section class="stats" aria-label="数据概览">
    <div class="stat"><span class="stat-k">在册商品</span><span class="stat-v" id="stTotal">—</span><span class="stat-u">款 · 淘宝在售</span></div>
    <div class="stat"><span class="stat-k">京东有报价</span><span class="stat-v" id="stJD">—</span><span class="stat-u">款 · 慢慢买收录</span></div>
    <div class="stat"><span class="stat-k">拼多多有报价</span><span class="stat-v hl" id="stPDD">—</span><span class="stat-u">款 · 收录有限</span></div>
    <div class="stat"><span class="stat-k">淘宝最低价</span><span class="stat-v" id="stMin">—</span><span class="stat-u">元 · 在册范围内</span></div>
    <div class="stat"><span class="stat-k">数据快照</span><span class="stat-v date" id="stDate">—</span><span class="stat-u">静态 · 非实时</span></div>
  </section>
  </section>

  <section class="panel">
    <div class="sh"><span class="sh-no">04</span><span class="sh-cn">导购问答</span>
      <span class="sh-en">Ask the Guide</span>      <span class="sh-rule"></span>
      <button type="button" class="sh-x sh-x-btn" id="askMode" title="点击配置大模型 / 图像模型 Key">Local bridge · ready</button></div>
  <section class="ask" id="ask" aria-label="导购问答">
    <div class="ask-head">
      <span class="k">Chat with the index</span>
      <h2>向导购提问</h2>
      <p>启动本地桥接服务后由大模型实时回答；未启动时自动降级为只读 CSV 的规则引擎，回答不编造。启动方式：双击 <b>start_server.bat</b>（或 <b>python serve.py</b>），密钥只留在本机。</p>
      <button type="button" class="ask-cfg" id="askCfg">模型设置 · 填 Key ↗</button>
    </div>
    <div class="ask-main">
      <form class="ask-form" id="askForm">
        <input id="askInput" type="text" placeholder="例如：预算500以内的单板雪服 / JEEP 哪个平台便宜"
               autocomplete="off" aria-label="输入导购问题">
        <button type="submit">提问 ↗</button>
      </form>
      <div class="ask-quick" id="askQuick"></div>
      <div class="ask-answer" id="askAnswer" hidden></div>
    </div>
  </section>
  </section>

  <section class="panel">
    <div class="sh"><span class="sh-no">05</span><span class="sh-cn">装备目录</span>
      <span class="sh-en">Field Catalogue</span><span class="sh-rule"></span>
      <span class="sh-x">Filter · compare · inspect</span></div>
  <div class="work">
    <aside class="filters" aria-label="筛选条件">
      <div class="fhead"><span>Filters / 筛选</span><button type="button" id="resetAll">清空条件</button></div>
      <div class="fbody">
        <div class="fgroup">
          <label class="glabel" for="fKw">关键词</label>
          <input class="finput" type="search" id="fKw" placeholder="品牌 / 型号，如 JEEP" autocomplete="off">
          <div class="fnote">匹配商品全名</div>
        </div>
        <div class="fgroup">
          <span class="glabel">滑行类型</span><div class="chips" id="fRide"></div>
        </div>
        <div class="fgroup">
          <span class="glabel">品类</span><div class="chips" id="fCat"></div>
        </div>
        <div class="fgroup">
          <span class="glabel">预算 / 元</span>
          <div class="range"><input class="finput" type="number" id="fPmin" min="0" placeholder="最低" aria-label="最低预算">
            <span>—</span><input class="finput" type="number" id="fPmax" min="0" placeholder="最高" aria-label="最高预算"></div>
        </div>
        <div class="fgroup">
          <span class="glabel">标称耐寒</span><div class="chips" id="fTemp"></div>
          <div class="fnote">仅显示标称耐寒不高于所选温度的款</div>
        </div>
        <div class="fgroup">
          <span class="glabel">防水指数下限</span><div class="chips" id="fWp"></div>
        </div>
        <div class="fgroup" style="border-bottom:0">
          <span class="glabel">数据完整度</span>
          <div class="fnote" id="gapNote"></div>
        </div>
      </div>
    </aside>

    <section class="catalog" aria-label="商品目录">
      <div class="catbar">
        <div class="catcount">显示 <b id="cnt">0</b> / <span id="total">0</span> 款</div>
        <div class="cattools">
          <label class="toggle"><input type="checkbox" id="onlyMulti"><span>仅看多平台报价</span></label>
          <label class="toggle">排序
            <select id="sort" aria-label="排序方式">
              <option value="price-asc">价格 低 → 高</option>
              <option value="price-desc">价格 高 → 低</option>
              <option value="wp">防水指数优先</option>
              <option value="spread">跨平台差价最大</option>
            </select>
          </label>
        </div>
      </div>
      <div class="colhead" aria-hidden="true">
        <span></span><span>Item / 商品</span><span class="ch-spec">Spec / 参数</span>
        <span class="ch-price">Price by platform / 品牌级报价</span><span></span>
      </div>
      <div id="rows" class="rows"></div>
      <div class="empty" id="empty">
        <h3>No match</h3>
        <p>没有符合全部条件的款式。试着放宽预算，或去掉一两个筛选条件。</p>
        <button class="btn-solid" type="button" id="emptyReset">清空全部条件</button>
      </div>
    </section>
  </div>
  </section>
__GAME_HTML__

  <section class="panel" id="fit">
    <div class="sh"><span class="sh-no">07</span><span class="sh-cn">真人试穿</span>
      <span class="sh-en">Virtual Fitting</span><span class="sh-rule"></span>
      <span class="sh-x" id="fitMode">Bridge check…</span></div>
  <div class="fit">
    <div class="fit-side">
      <span class="fit-kicker">Try it on / 07</span>
      <h2>拍一张，<em>穿上雪服</em></h2>
      <p class="fit-lead">上传一张全身照，选一款在册雪服，AI 照着商品图给你换装。照片只在生成时临时使用，用完即从本机删除。</p>

      <div class="fit-field">
        <label for="fitFile">01 / 上传全身照</label>
        <div class="fit-file" id="fitDrop">
          <input type="file" id="fitFile" accept="image/*" aria-label="上传全身照">
          <div>
            <span class="ff-ico" aria-hidden="true">＋</span>
            <b>点击选择 / 拖入照片</b>
            <small>建议正面全身、光线均匀</small>
          </div>
        </div>
        <div class="fit-preview" id="fitPreview" hidden>
          <img id="fitPreviewImg" alt="待试穿照片预览">
          <button type="button" id="fitClear" aria-label="移除照片">✕</button>
        </div>
      </div>

      <div class="fit-field">
        <label for="fitSuit">02 / 选择雪服</label>
        <select class="fit-select" id="fitSuit" aria-label="选择要试穿的雪服"></select>
      </div>

      <div class="fit-field">
        <span class="fit-label">03 / 出图模式</span>
        <div class="fit-modes" role="group" aria-label="出图模式">
          <button type="button" class="fit-mode on" data-mode="quick">
            <b>快速单张</b><small>约 20-40 秒</small></button>
          <button type="button" class="fit-mode" data-mode="grid">
            <b>九宫格多角度</b><small>1-2 分钟</small></button>
        </div>
      </div>

      <button type="button" class="fit-run" id="fitRun">生成试穿图 →</button>

      <div class="fit-field" id="fitKeyBox" hidden style="margin-top:18px">
        <label for="fitKey">图像服务 Key（首次使用填一次）</label>
        <div class="fit-keyrow">
          <input class="fit-key" type="password" id="fitKey" placeholder="sk-…" autocomplete="off">
          <button type="button" id="fitKeySave">保存</button>
        </div>
        <div class="fit-keyhint" id="fitKeyHint">Key 只保存在本机 config.json，不写进网页、不发给别人。<b>需先启动本地服务</b>（双击 start_server.bat）。</div>
      </div>
    </div>

    <div class="fit-stage" id="fitStage" aria-live="polite">
      <div class="fit-empty" id="fitEmpty">
        <div class="fe-mark" aria-hidden="true">TRY–ON</div>
        <h3>等待上传照片</h3>
        <p>左边选好照片和雪服后点生成。<br>不启动本地服务时，本板块会说明如何开启。</p>
      </div>
    </div>
  </div>
  </section>

  <footer>
    <div>
      <b>数据来源</b>　ski_suits.csv（淘宝在售商品与参数）· price_compare.csv（三平台报价与来源链接）。京东 / 拼多多价格经慢慢买同品牌爆料补齐，为品牌级参考价，非同 SKU 实时价。<br>
      <b>数据缺口</b>　版型、尺码表、优缺点等参数位于商品详情图片中，文本采集未覆盖；耐寒、防水、透湿字段也仅部分商品标注，界面中以「—」显示，不代表商品不具备该属性。<br>
      <b>更新方式</b>　替换两份 CSV 后重跑 <b>python build_web.py</b> 即可重建本页。
    </div>
    <div class="ft-meta">SNOWLINE INDEX / 26<br><span id="ftGen"></span><br>STATIC SNAPSHOT · NO LIVE FETCH</div>
  </footer>
</main>

<div class="scrim" id="scrim"></div>
<aside class="drawer" id="drawer" role="dialog" aria-modal="true" aria-labelledby="dTitle" hidden>
  <div class="dhead"><span id="dNo">ITEM / —</span><button class="dclose" id="dclose" type="button" aria-label="关闭详情">✕</button></div>
  <div class="dbody" id="dBody"></div>
</aside>

<div class="mk" id="mk" role="dialog" aria-modal="true" aria-labelledby="mkTitle" hidden>
  <div class="mk-card">
    <div class="mk-head">
      <div>
        <div class="mk-k">Model access</div>
        <h3 id="mkTitle">配置模型 Key</h3>
      </div>
      <button class="mk-x" id="mkX" type="button" aria-label="关闭">✕</button>
    </div>
    <div class="mk-body">
      <div class="mk-group">
        <div class="mk-t"><b>大模型 · 导购问答</b><span class="mk-st" id="mkLLMSt">检测中…</span></div>
        <div class="mk-row"><label for="mkLLM">API Key</label>
          <input id="mkLLM" type="password" placeholder="sk-…" autocomplete="off"></div>
        <div class="mk-row"><label for="mkBase">接口地址</label>
          <input id="mkBase" type="text" placeholder="https://api.deepseek.com/v1" autocomplete="off"></div>
        <div class="mk-row"><label for="mkModel">模型名</label>
          <input id="mkModel" type="text" placeholder="deepseek-chat" autocomplete="off"></div>
        <p class="mk-hint">任何 OpenAI 兼容接口都行（DeepSeek / 智谱 / 通义 / 中转站）。地址和模型名留空则用默认值。<b>Key 只保存在本机 config.json，不会写进网页，也不会随 Git 提交。</b></p>
      </div>
      <div class="mk-group">
        <div class="mk-t"><b>图像模型 · 虚拟试衣</b><span class="mk-st" id="mkImgSt">检测中…</span></div>
        <div class="mk-row"><label for="mkImg">API Key</label>
          <input id="mkImg" type="password" placeholder="sk-…（缺省则试衣不可用）" autocomplete="off"></div>
        <p class="mk-hint">试衣必须用支持图生图的模型。没有这个 Key 时，问答仍然正常，只有试衣板块会提示未配置。</p>
      </div>
    </div>
    <div class="mk-foot">
      <div class="mk-msg" id="mkMsg">本地服务：检测中…</div>
      <button class="mk-save" id="mkSave" type="button">保存到本机</button>
    </div>
  </div>
</div>

<script>
const SUITS = __SUITS__;
const PRICES = __PRICES__;
const GEN = "__GEN_AT__";

const $ = id => document.getElementById(id);
const num = v => { const n = parseFloat(v); return Number.isFinite(n) ? n : null; };
const esc = s => { const d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; };
const escA = s => esc(s).replace(/"/g, '&quot;');
const PLATS = ["淘宝", "京东", "拼多多"];
const BRANDS = [["JOHN SNOW","JS"],["COSONE","CO"],["INWIND","IW"],["ARCTIC QUEEN","AQ"],["JEEP","JP"],["B家","BJ"]];

function brandOf(name){
  const u = String(name || '').toUpperCase();
  for (const [b, mark] of BRANDS) if (u.includes(b)) return { name: b, mark };
  return { name: "UNLISTED", mark: "—" };
}

const PM = new Map(PRICES.map(r => [String(r["商品名称"]).trim(), r]));
function pricesOf(p){
  const r = PM.get(String(p["商品名称"]).trim());
  if (!r) return PLATS.map(k => ({ k, v: null, link: '' }));
  return PLATS.map(k => ({ k, v: num(r[k + "售价"]), link: String(r[k + "链接"] || "").trim() }));
}
function spreadOf(p){
  const v = pricesOf(p).map(x => x.v).filter(x => x !== null);
  return v.length >= 2 ? Math.max(...v) - Math.min(...v) : 0;
}
function imgFail(el){
  const box = el.closest('.thumb,.dimg');
  el.remove();
  if (!box || box.querySelector('.ph')) return;
  const d = document.createElement('div');
  d.className = 'ph';
  d.textContent = box.dataset.mark || '—';
  box.appendChild(d);
}

/* ── 筛选状态 ── */
const S = { q:'', ride:'全部', cat:'全部', min:null, max:null, temp:'', wp:'', multi:false, sort:'price-asc' };
const uniq = col => [...new Set(SUITS.map(p => String(p[col] || '').trim()).filter(Boolean))];
const tempVals = uniq("适用最低温度").map(num).filter(v => v !== null).sort((a,b) => b-a).map(String);
const wpVals   = uniq("防水指数").map(num).filter(v => v !== null).sort((a,b) => a-b).map(String);

function chipRow(id, key, vals, fmt){
  $(id).innerHTML = vals.map(v =>
    `<button class="chip" type="button" data-key="${key}" data-val="${escA(v)}" aria-pressed="${S[key] === v}">${esc(fmt ? fmt(v) : v)}</button>`
  ).join('');
}
function renderChips(){
  // 问答引擎可能给出数据里没有的温度/防水档位，追加进去让选中态可见
  const tv = [...tempVals]; if (S.temp && !tv.includes(S.temp)) tv.push(S.temp);
  const wv = [...wpVals];   if (S.wp && !wv.includes(S.wp)) wv.push(S.wp);
  chipRow("fRide", "ride", ["全部", ...uniq("适配滑行类型")]);
  chipRow("fCat",  "cat",  ["全部", ...uniq("品类")]);
  chipRow("fTemp", "temp", ["", ...tv], v => v === '' ? '不限' : '≤ ' + v + '℃');
  chipRow("fWp",   "wp",   ["", ...wv], v => v === '' ? '不限' : '≥ ' + (num(v)/1000) + 'K');
}

function filtered(){
  let rows = SUITS.map((p, i) => ({ p, i })).filter(({ p }) => {
    const price = num(p["售价"]);
    if (S.q && !String(p["商品名称"] || '').toLowerCase().includes(S.q.toLowerCase())) return false;
    if (S.ride !== '全部' && String(p["适配滑行类型"] || '').trim() !== S.ride) return false;
    if (S.cat !== '全部' && String(p["品类"] || '').trim() !== S.cat) return false;
    if (S.min !== null && (price === null || price < S.min)) return false;
    if (S.max !== null && (price === null || price > S.max)) return false;
    if (S.temp !== '') { const t = num(p["适用最低温度"]); if (t === null || t > num(S.temp)) return false; }
    if (S.wp !== '')   { const w = num(p["防水指数"]);     if (w === null || w < num(S.wp))   return false; }
    if (S.multi && pricesOf(p).filter(x => x.v !== null).length < 2) return false;
    return true;
  });
  rows.sort((a, b) => {
    if (S.sort === 'wp')     return (num(b.p["防水指数"]) ?? -1) - (num(a.p["防水指数"]) ?? -1);
    if (S.sort === 'spread') return spreadOf(b.p) - spreadOf(a.p);
    const pa = num(a.p["售价"]) ?? 1e9, pb = num(b.p["售价"]) ?? 1e9;
    return S.sort === 'price-desc' ? pb - pa : pa - pb;
  });
  return rows;
}

const fmtK = v => v === null ? null : (v >= 1000 ? (v / 1000) + 'K' : String(v));
const fmtT = v => v === null ? null : '−' + Math.abs(v) + '℃';

function rowHTML(p, i, k){
  const br = brandOf(p["商品名称"]);
  const img = String(p["商品图URL"] || "").trim();
  const pr = pricesOf(p);
  const vals = pr.map(x => x.v).filter(v => v !== null);
  const comparable = vals.length >= 2;
  const best = vals.length ? Math.min(...vals) : null;
  const cells = pr.map(x => {
    const isBest = comparable && x.v !== null && x.v === best;
    let note = '';
    if (x.v === null) note = '未收录';
    else if (isBest) note = '最低价';
    else if (comparable) note = '+¥' + Math.round(x.v - best);
    return `<div class="pc${x.v === null ? ' miss' : ''}${isBest ? ' best' : ''}">
      <span class="pc-k">${esc(x.k)}</span>
      <span class="pc-v">${x.v === null ? '—' : '¥' + Math.round(x.v)}</span>
      <span class="pc-note">${esc(note)}</span>
    </div>`;
  }).join('');
  const spec = (k, v) => `<div class="sp${v === null || v === '' ? ' na' : ''}">
    <span class="sp-k">${k}</span><span class="sp-v">${v === null || v === '' ? '—' : esc(v)}</span></div>`;
  const no = String(i + 1).padStart(2, '0');
  return `<article class="row" style="--i:${k || 0}">
    <div class="thumb" data-mark="${escA(br.mark)}">
      ${img ? `<img src="${escA(img)}" alt="" loading="lazy" onerror="imgFail(this)">` : `<div class="ph">${esc(br.mark)}</div>`}
    </div>
    <div class="item">
      <div class="bd">${esc(br.name)}</div>
      <div class="nm">${esc(p["商品名称"])}</div>
      <div class="sub">NO. ${no} · ${esc(p["平台"] || '—')}${p["品类"] ? ' · ' + esc(p["品类"]) : ''}</div>
    </div>
    <div class="specs">
      ${spec('防水', fmtK(num(p["防水指数"])))}
      ${spec('透湿', fmtK(num(p["透湿指数"])))}
      ${spec('耐寒', fmtT(num(p["适用最低温度"])))}
      ${spec('滑行', String(p["适配滑行类型"] || '').trim() || null)}
    </div>
    <div class="prices">${cells}</div>
    <div class="act"><button class="detail" type="button" data-i="${i}" aria-label="查看 ${escA(p["商品名称"])} 的详情与比价">↗</button></div>
  </article>`;
}

let MOTION = true;   // 系统偏好「减少动效」时会在末尾关掉
function render(animate){
  const rows = filtered();
  $('cnt').textContent = rows.length;
  $('rows').innerHTML = rows.map(({ p, i }, k) => rowHTML(p, i, k)).join('');
  $('empty').classList.toggle('show', rows.length === 0);
  // 只在「离散操作」（点筛选/排序/应用问答条件）时错峰入场；
  // 输入框逐字触发 render 不带 animate，避免每敲一个字整表重播。
  if (animate && MOTION && rows.length) {
    const box = $('rows'), cnt = $('cnt');
    box.classList.remove('anim'); void box.offsetWidth; box.classList.add('anim');
    clearTimeout(render._t);
    render._t = setTimeout(() => box.classList.remove('anim'), 900);
    cnt.classList.remove('bump'); void cnt.offsetWidth; cnt.classList.add('bump');
  }
}

/* ── 导购问答：本地规则引擎（与 agent.py --rule 同源，零后端零 LLM） ── */
const QUICK = ["预算500以内有什么", "能扛零下20度的有哪些", "JEEP 哪个平台便宜",
               "有没有 John snow 的雪服", "夹棉的有哪些"];
const BRANDS_IN_DATA = BRANDS.map(x => x[0])
  .filter(b => SUITS.some(p => String(p["商品名称"]).toLowerCase().includes(b.toLowerCase())));

function parseAsk(q){
  const t = String(q).trim(), lo = t.toLowerCase();
  const c = { q:t, brand:'', compare:false, ride:'', cat:'', budget:null, temp:null, wp:null };
  c.brand = BRANDS_IN_DATA.find(b => lo.includes(b.toLowerCase())) || '';
  c.compare = /比价|哪个平台|哪里买|多少钱|便宜|最便宜|报价/.test(t);
  for (const w of uniq("适配滑行类型")) if (t.includes(w)) { c.ride = w; break; }
  for (const w of uniq("品类"))       if (t.includes(w)) { c.cat = w; break; }
  const mT = /零下\s*(\d+)\s*[度℃]?|[-−–]\s*(\d+)\s*[度℃]/.exec(t);
  if (mT) c.temp = -Number(mT[1] || mT[2]);
  if (/预算|以内|以下|不超过/.test(t)) {
    const mB = /(\d{3,5})\s*(?:元|块)?/.exec(t);
    if (mB) c.budget = Number(mB[1]);
  }
  const mW = /(\d{4,5})\s*(?:mm)?\s*防水|防水\s*(?:至少|≥|达到)?\s*(\d{4,5})/.exec(t);
  if (mW) c.wp = Number(mW[1] || mW[2]);
  return c;
}
function condTags(c){
  const t = [];
  if (c.brand) t.push('品牌 ' + c.brand);
  if (c.ride) t.push('滑行 ' + c.ride);
  if (c.cat) t.push('品类 ' + c.cat);
  if (c.budget !== null) t.push('预算 ≤ ¥' + c.budget);
  if (c.temp !== null) t.push('耐寒 ≤ ' + c.temp + '℃');
  if (c.wp !== null) t.push('防水 ≥ ' + c.wp + 'mm');
  if (c.compare) t.push('跨平台比价');
  return t;
}
function askFilter(c){
  const rows = SUITS.map((p, i) => ({ p, i })).filter(({ p }) => {
    const price = num(p["售价"]);
    if (c.brand && !String(p["商品名称"]).toLowerCase().includes(c.brand.toLowerCase())) return false;
    if (c.ride && String(p["适配滑行类型"] || '').trim() !== c.ride) return false;
    if (c.cat && String(p["品类"] || '').trim() !== c.cat) return false;
    if (c.budget !== null && (price === null || price > c.budget)) return false;
    if (c.temp !== null) { const v = num(p["适用最低温度"]); if (v === null || v > c.temp) return false; }
    if (c.wp !== null)   { const v = num(p["防水指数"]);     if (v === null || v < c.wp)   return false; }
    return true;
  });
  rows.sort((a, b) => (num(a.p["售价"]) ?? 1e9) - (num(b.p["售价"]) ?? 1e9));
  return rows.slice(0, 5);
}
function emptyHint(){
  const temps = SUITS.map(p => num(p["适用最低温度"])).filter(v => v !== null);
  const minT = temps.length ? Math.min(...temps) : null;
  return '没有符合全部条件的款式。当前在册数据边界：最低标称耐寒 ' + (minT === null ? '未标注' : minT + '℃') +
         '，防水 / 透湿 / 品类仅部分商品标注；像「单板 + 夹棉」这类组合在现有 14 款里确实没有交集，不是筛选出错。建议去掉一两个条件或换个品牌关键词。';
}
function compareHTML(c){
  const kw = c.brand || String(c.q)
    .replace(/比价|哪个平台|哪里买|多少钱|最便宜|便宜|在|买|一下|帮我|看看|的|？|\?/g, '').trim();
  if (!kw) return { type:'empty', body:'请说出要对比的品牌或商品名，例如「JEEP 哪个平台便宜」。' };
  const hits = PRICES.filter(r => String(r["商品名称"]).toLowerCase().includes(kw.toLowerCase())).slice(0, 5);
  if (!hits.length) return { type:'empty',
    body:'比价表里没有与「' + kw + '」匹配的商品。当前在册品牌：' + BRANDS_IN_DATA.join(' / ') + '。' };
  const items = hits.map(r => {
    const ps = PLATS.map(k => ({ k, v: num(r[k + "售价"]) }));
    const vals = ps.map(x => x.v).filter(v => v !== null);
    const best = vals.length ? Math.min(...vals) : null;
    const idx = SUITS.findIndex(p => String(p["商品名称"]).trim() === String(r["商品名称"]).trim());
    const line = ps.map(x => x.v === null
      ? `<span>${x.k} —</span>`
      : `<span class="${x.v === best && vals.length > 1 ? 'hit' : ''}">${x.k} ¥${Math.round(x.v)}</span>`).join('');
    return `<div class="aa-item"><div style="min-width:0">
      <div class="nm">${esc(r["商品名称"])}</div>
      <div class="aa-plats">${line}${vals.length > 1
        ? `<span>· 最低 ${esc(ps.find(x => x.v === best).k)}，差价 ¥${Math.round(Math.max(...vals) - best)}</span>` : ''}</div>
    </div>${idx >= 0 ? `<button type="button" data-open="${idx}">详情 ↗</button>` : ''}</div>`;
  }).join('');
  return { type:'compare',
    body:`<div class="aa-res">${items}</div><div class="aa-note">口径：品牌级参考价（同品牌同品类，非同一 SKU）；京东 / 拼多多来自慢慢买爆料，链接为报价来源页而非商品页。</div>` };
}
function askReply(q){
  const c = parseAsk(q), tags = condTags(c);
  const hasFilter = c.brand || c.ride || c.cat || c.budget !== null || c.temp !== null || c.wp !== null;
  let r;
  if (c.compare) r = compareHTML(c);
  else if (!hasFilter) r = { type:'help', body:'没识别出明确条件。可以直接点这些示例问句：<div class="aa-eg">' +
    ['预算500以内有什么', '能扛零下20度的有哪些', 'JEEP 哪个平台便宜'].map(q =>
      `<button class="qbtn" type="button" data-q="${escA(q)}">${esc(q)}</button>`).join('') + '</div>' };
  else {
    const rows = askFilter(c);
    if (!rows.length) r = { type:'empty', body: emptyHint() };
    else r = { type:'list', body:`<div class="aa-res">` + rows.map(({ p, i }) => {
      const price = num(p["售价"]);
      return `<div class="aa-item">
        <div class="nm">${esc(p["商品名称"])}</div>
        <div style="display:flex;align-items:center;gap:12px">
          <span class="pv">¥${price === null ? '—' : Math.round(price)}</span>
          <button type="button" data-open="${i}">详情 ↗</button>
        </div></div>`;
    }).join('') + `</div><div class="aa-note">按价格从低到高，最多 5 款。参数空缺字段不参与数值条件判断。</div>` };
  }
  return { c, tags, ...r };
}
let lastAsk = null;
const API_BASE = 'http://127.0.0.1:8787';
let askSeq = 0;   // 连续提问时，旧请求回来不许覆盖新回答

/* 极简 Markdown 渲染：先转义，再套用有限语法，防 XSS */
function mdInline(s){
  return s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`([^`]+)`/g, '<code>$1</code>');
}
function mdToHtml(raw){
  const h = esc(raw == null ? '' : String(raw));
  let out = [], inUl = false;
  const closeUl = () => { if (inUl) { out.push('</ul>'); inUl = false; } };
  const lines = h.split(/\r?\n/);
  const isSep = s => /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$/.test(s);
  const cells = s => s.replace(/^\s*\|/, '').replace(/\|\s*$/, '').split('|').map(x => x.trim());
  for (let i = 0; i < lines.length; i++) {
    let t = lines[i].trim();
    if (!t) { closeUl(); continue; }
    // Markdown 管道表格：本行以 | 开头，且下一行是 |---|---| 分隔行
    if (t.indexOf('|') === 0 && i + 1 < lines.length && isSep(lines[i + 1].trim())) {
      closeUl();
      const head = cells(t);
      let tbl = '<div class="aa-tbl"><table><thead><tr>' +
        head.map(c => '<th>' + mdInline(c) + '</th>').join('') + '</tr></thead><tbody>';
      i += 2;
      while (i < lines.length && lines[i].trim().indexOf('|') === 0) {
        tbl += '<tr>' + cells(lines[i].trim()).map(c => '<td>' + mdInline(c) + '</td>').join('') + '</tr>';
        i++;
      }
      i--;
      out.push(tbl + '</tbody></table></div>');
      continue;
    }
    t = mdInline(t);
    if (/^#{1,4}\s+/.test(t)) { closeUl(); out.push('<h3>' + t.replace(/^#{1,4}\s+/, '') + '</h3>'); continue; }
    if (/^[-*·]\s+/.test(t)) {
      if (!inUl) { out.push('<ul>'); inUl = true; }
      out.push('<li>' + t.replace(/^[-*·]\s+/, '') + '</li>'); continue;
    }
    closeUl();
    out.push('<p>' + t + '</p>');
  }
  closeUl();
  return out.join('');
}
function askFrame(q, body, tags, modeClass, modeText, applyable){
  const box = $('askAnswer');
  box.hidden = false;
  box.innerHTML = `<div class="aa-top"><span class="aa-q">${esc(q)}</span>
      <button class="aa-clear" type="button" id="aaClear">收起</button></div>
    ${tags.length ? `<div class="aa-cond"><span class="cl">识别到</span>${tags.map(t => `<span class="ct">${esc(t)}</span>`).join('')}</div>` : ''}
    ${body}
    <div class="aa-foot">
      ${applyable ? '<button class="aa-apply" type="button" id="aaApply">把条件应用到目录 ↓</button>' : '<span></span>'}
      <span class="aa-mode ${modeClass}">${modeText}</span>
    </div>`;
}
function renderAsk(q){
  const seq = ++askSeq;
  const box = $('askAnswer');
  box.hidden = false;
  box.innerHTML = `<div class="aa-top"><span class="aa-q">${esc(q)}</span>
      <button class="aa-clear" type="button" id="aaClear">收起</button></div>
    <div class="aa-think">正在连接本地模型…</div>`;
  fetch(API_BASE + '/api/ask', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ question: q }), signal: AbortSignal.timeout(90000)
  })
  .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
  .then(d => {
    if (seq !== askSeq) return;
    if (!d.answer) throw new Error('空回答');
    const c = parseAsk(q);
    lastAsk = c;
    const tags = condTags(c);
    const deg = d.degraded === true;
    askFrame(q, '<div class="aa-md">' + mdToHtml(d.answer) + '</div>', tags,
             deg ? 'rule' : 'llm',
             deg ? 'LOCAL RULE ENGINE · 模型暂不可用' : ('LOCAL LLM · ' + esc(d.model || 'model')),
             tags.length > 0);
    if (deg) {
      const hint = document.createElement('div');
      hint.className = 'aa-fallback';
      hint.textContent = '大模型接口本次调用失败（' + (d.error || '上游不可用') + '），已自动改用本地规则引擎，数据与筛选逻辑完全一致。';
      $('askAnswer').querySelector('.aa-foot').before(hint);
    }
  })
  .catch(() => {
    if (seq !== askSeq) return;
    const a = askReply(q);
    lastAsk = a.c;
    const body = a.type === 'empty' ? `<div class="aa-note">${esc(a.body)}</div>`
      : a.type === 'help' ? `<div class="aa-note">${a.body}</div>` : a.body;
    askFrame(q, body, a.tags, 'rule', 'LOCAL RULE ENGINE · NO LLM', a.type === 'list');
    const hint = document.createElement('div');
    hint.className = 'aa-fallback';
    hint.textContent = '本地模型服务未启动，已用离线规则回答。想用大模型：双击 start_server.bat 后刷新页面。';
    $('askAnswer').querySelector('.aa-foot').before(hint);
  });
}
function applyAsk(c){
  S.q = c.brand || '';
  S.ride = c.ride || '全部';
  S.cat = c.cat || '全部';
  S.min = null; S.max = c.budget;
  S.temp = c.temp === null ? '' : String(c.temp);
  S.wp = c.wp === null ? '' : String(c.wp);
  S.multi = false;
  $('fKw').value = S.q;
  $('fPmin').value = '';
  $('fPmax').value = c.budget === null ? '' : c.budget;
  $('onlyMulti').checked = false;
  renderChips(); render(true);
  document.querySelector('.catalog').scrollIntoView({ behavior:'smooth', block:'start' });
}

/* ── 详情抽屉 ── */
let lastFocus = null;
function drawerHTML(p, i){
  const br = brandOf(p["商品名称"]);
  const img = String(p["商品图URL"] || "").trim();
  const pr = pricesOf(p);
  const vals = pr.map(x => x.v).filter(v => v !== null);
  const comparable = vals.length >= 2;
  const best = vals.length ? Math.min(...vals) : null;
  const rows = pr.map(x => {
    const isBest = comparable && x.v !== null && x.v === best;
    const isTB = x.k === '淘宝';
    const linkLabel = isTB ? '打开淘宝商品页 ↗' : '查看报价来源 ↗';
    return `<div class="dprice${x.v === null ? ' miss' : ''}${isBest ? ' best' : ''}">
      <div class="pn">${esc(x.k)}<small>${isTB ? '商品页直链' : '慢慢买爆料页 · 非商品页'}</small></div>
      <div style="text-align:right">
        <div class="pv">${x.v === null ? '—' : '¥' + Math.round(x.v)}</div>
        <div class="pnote">${x.v === null ? '未收录' : isBest ? '最低价' : comparable ? '+¥' + Math.round(x.v - best) : '单一报价'}</div>
        ${x.link ? `<a class="dlink" href="${escA(x.link)}" target="_blank" rel="noopener noreferrer">${linkLabel}</a>` : ''}
      </div>
    </div>`;
  }).join('');
  const dl = (k, v, na) => `<div><dt>${k}</dt><dd class="${na ? 'na' : ''}">${na ? '未采集' : esc(v)}</dd></div>`;
  const val = (v, fmt) => { const n = num(v); return { txt: n === null ? '' : (fmt ? fmt(n) : String(n)), na: n === null }; };
  const a = val(p["防水指数"], v => v.toLocaleString() + ' mm');
  const b = val(p["透湿指数"], v => v.toLocaleString() + ' g');
  const c = val(p["适用最低温度"], v => '−' + Math.abs(v) + ' ℃');
  const d = { txt: String(p["适配滑行类型"] || '').trim(), na: !String(p["适配滑行类型"] || '').trim() };
  const e = { txt: String(p["品类"] || '').trim(), na: !String(p["品类"] || '').trim() };
  const f = { txt: String(p["版型"] || '').trim(), na: !String(p["版型"] || '').trim() };
  const g = { txt: String(p["尺码表"] || '').trim(), na: !String(p["尺码表"] || '').trim() };
  const h = { txt: String(p["优缺点"] || '').trim(), na: !String(p["优缺点"] || '').trim() };
  const spread = comparable ? Math.max(...vals) - Math.min(...vals) : null;
  const tbLink = String(p["商品链接"] || '').trim();
  return `<div class="dimg" data-mark="${escA(br.mark)}">
      ${img ? `<img src="${escA(img)}" alt="${escA(p["商品名称"])}" onerror="imgFail(this)">` : `<div class="ph">${esc(br.mark)}</div>`}
    </div>
    <div class="dbrand">${esc(br.name)} · NO. ${String(i + 1).padStart(2, '0')}</div>
    <h2 class="dtitle" id="dTitle">${esc(p["商品名称"])}</h2>
    <div class="dsec"><h3>规格 / Specification</h3><dl class="dl">
      ${dl('平台', '淘宝', false)}${dl('售价', '¥' + Math.round(num(p["售价"]) || 0), false)}
      ${dl('防水指数', a.txt, a.na)}${dl('透湿指数', b.txt, b.na)}
      ${dl('标称耐寒', c.txt, c.na)}${dl('滑行类型', d.txt, d.na)}
      ${dl('品类', e.txt, e.na)}${dl('版型', f.txt, f.na)}
      ${dl('尺码表', g.txt, g.na)}${dl('优缺点', h.txt, h.na)}
    </dl><div class="fnote" style="margin-top:10px">「未采集」表示详情页以图片承载该参数，文本采集未覆盖，并非商品不具备此属性。</div></div>
    <div class="dsec"><h3>三平台报价 / Price by platform</h3>
      ${rows}
      ${spread !== null ? `<div class="dspread">最大差价 ¥${Math.round(spread)} · 共 ${vals.length} 个平台有报价</div>` : '<div class="dspread">仅 1 个平台有报价，无可比差价</div>'}
    </div>
    <div class="dsec"><h3>口径 / Data note</h3>
      <div class="dnote">比价为<strong>品牌级</strong>参考（同品牌同品类，非同一 SKU）。京东 / 拼多多报价来自慢慢买收录的同品牌爆料，链接指向报价来源页；识货与京东自动化采集在本环境不可用。请下单前自行核对具体型号与规格。</div>
    </div>
    <div class="dcta">
      ${tbLink ? `<a class="primary" href="${escA(tbLink)}" target="_blank" rel="noopener noreferrer">淘宝商品页 ↗</a>` : ''}
      <a class="ghost" href="#" id="dBack">返回目录</a>
    </div>`;
}

function openDrawer(i){
  const p = SUITS[i];
  if (!p) return;
  lastFocus = document.activeElement;
  $('dNo').textContent = 'ITEM / NO. ' + String(i + 1).padStart(2, '0');
  $('dBody').innerHTML = drawerHTML(p, i);
  $('drawer').hidden = false;
  requestAnimationFrame(() => { $('drawer').classList.add('open'); $('scrim').classList.add('open'); });
  document.body.style.overflow = 'hidden';
  $('dclose').focus();
}
function closeDrawer(){
  if ($('drawer').hidden) return;
  $('drawer').classList.remove('open');
  $('scrim').classList.remove('open');
  document.body.style.overflow = '';
  setTimeout(() => { $('drawer').hidden = true; }, 380);
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
function resetAll(){
  Object.assign(S, { q:'', ride:'全部', cat:'全部', min:null, max:null, temp:'', wp:'', multi:false, sort:'price-asc' });
  $('fKw').value = ''; $('fPmin').value = ''; $('fPmax').value = '';
  $('onlyMulti').checked = false; $('sort').value = 'price-asc';
  renderChips(); render(true);
}

/* ── 事件 ── */
document.addEventListener('click', e => {
  const chip = e.target.closest('.chip');
  if (chip) { S[chip.dataset.key] = chip.dataset.val; renderChips(); render(true); return; }
  const btn = e.target.closest('.detail');
  if (btn) { openDrawer(Number(btn.dataset.i)); return; }
  if (e.target.closest('#dBack')) { e.preventDefault(); closeDrawer(); return; }
  const qb = e.target.closest('.qbtn');
  if (qb) { $('askInput').value = qb.dataset.q; renderAsk(qb.dataset.q); return; }
  if (e.target.closest('#aaClear')) { $('askAnswer').hidden = true; return; }
  if (e.target.closest('#aaApply')) { if (lastAsk) applyAsk(lastAsk); return; }
  const op = e.target.closest('[data-open]');
  if (op) { openDrawer(Number(op.dataset.open)); return; }
  if (e.target.closest('#askJump')) { setTimeout(() => $('askInput').focus(), 360); }
});
$('fKw').addEventListener('input', e => { S.q = e.target.value.trim(); render(); });
$('fPmin').addEventListener('input', e => { S.min = e.target.value === '' ? null : num(e.target.value); render(); });
$('fPmax').addEventListener('input', e => { S.max = e.target.value === '' ? null : num(e.target.value); render(); });
$('onlyMulti').addEventListener('change', e => { S.multi = e.target.checked; render(true); });
$('sort').addEventListener('change', e => { S.sort = e.target.value; render(true); });
$('resetAll').addEventListener('click', resetAll);
$('emptyReset').addEventListener('click', resetAll);
$('dclose').addEventListener('click', closeDrawer);
$('scrim').addEventListener('click', closeDrawer);
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDrawer(); });

/* ── 概览数字 ── */
const jdCount   = SUITS.filter(p => pricesOf(p)[1].v !== null).length;
const pddCount  = SUITS.filter(p => pricesOf(p)[2].v !== null).length;
const tbPrices  = SUITS.map(p => num(p["售价"])).filter(v => v !== null);
const gapCols   = [["防水","防水指数"],["透湿","透湿指数"],["耐寒","适用最低温度"],["滑行","适配滑行类型"],["品类","品类"]]
  .map(([label, col]) => label + ' ' + SUITS.filter(p => !String(p[col] || '').trim()).length + '/' + SUITS.length);
$('heroCount').textContent = SUITS.length;
$('stTotal').textContent  = SUITS.length;
$('stJD').textContent     = jdCount;
$('stPDD').textContent    = pddCount;
$('stMin').textContent    = tbPrices.length ? '¥' + Math.round(Math.min(...tbPrices)) : '—';
$('stDate').textContent   = GEN.slice(0, 10);
$('total').textContent    = SUITS.length;
$('ftGen').textContent    = 'GENERATED ' + GEN;
$('gapNote').textContent  = '参数空缺：' + gapCols.join(' · ') + '。「—」为图片参数未采集，数值筛选按不满足处理。';

$('askQuick').innerHTML = '<span class="ql">TRY /</span>' + QUICK.map(q =>
  `<button class="qbtn" type="button" data-q="${escA(q)}">${esc(q)}</button>`).join('');
$('askForm').addEventListener('submit', e => {
  e.preventDefault();
  const q = $('askInput').value.trim();
  if (q) renderAsk(q);
});

/* ── 真人试穿 ── */
const FIT = { file: null, mode: 'quick', busy: false, ready: false };
const fitStage = $('fitStage');

function fitSuitOptions() {
  $('fitSuit').innerHTML = SUITS.map((p, i) => {
    const price = num(p['售价']) !== null ? '¥' + num(p['售价']) : '';
    return `<option value="${i}">${esc(String(p['商品名称']).slice(0, 34))}${price ? ' · ' + price : ''}</option>`;
  }).join('');
}
fitSuitOptions();

function fitStageHTML(kind, html) {
  if (kind === 'empty') {
    fitStage.innerHTML = `<div class="fit-empty"><div class="fe-mark" aria-hidden="true">TRY–ON</div>
      <h3>${esc(html)}</h3><p id="fitEmptyMsg"></p></div>`;
  } else {
    fitStage.innerHTML = html;
  }
}

function fitReadFile(file) {
  if (!file || !file.type.startsWith('image/')) return;
  if (file.size > 12 * 1024 * 1024) { fitStageHTML('err',
    '<div class="fit-err">照片超过 12 MB，请换一张小一些的。<button type="button" id="fitAgain">重新选择</button></div>'); return; }
  const rd = new FileReader();
  rd.onload = () => {
    FIT.file = rd.result;
    $('fitPreviewImg').src = rd.result;
    $('fitPreview').hidden = false;
    fitStageHTML('empty', '照片已就绪');
    $('fitEmptyMsg').textContent = '选好雪服和模式后，点左侧「生成试穿图」。';
  };
  rd.readAsDataURL(file);
}
$('fitFile').addEventListener('change', e => fitReadFile(e.target.files[0]));
['dragenter', 'dragover'].forEach(ev => $('fitDrop').addEventListener(ev, e => {
  e.preventDefault(); $('fitDrop').classList.add('drag'); }));
['dragleave', 'drop'].forEach(ev => $('fitDrop').addEventListener(ev, e => {
  e.preventDefault(); $('fitDrop').classList.remove('drag'); }));
$('fitDrop').addEventListener('drop', e => {
  const f = e.dataTransfer.files[0]; if (f) fitReadFile(f);
});
$('fitClear').addEventListener('click', () => {
  FIT.file = null; $('fitFile').value = ''; $('fitPreview').hidden = true;
  fitStageHTML('empty', '等待上传照片');
  $('fitEmptyMsg').innerHTML = '左边选好照片和雪服后点生成。<br>不启动本地服务时，本板块会说明如何开启。';
});
document.querySelectorAll('.fit-mode').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('.fit-mode').forEach(x => x.classList.remove('on'));
  b.classList.add('on'); FIT.mode = b.dataset.mode;
}));

function fitNeedService() {
  fitStageHTML('err', '<div class="fit-err">试穿需要本地服务转发（密钥不能放进网页）。<br><br>' +
    '双击文件夹里的 <b>start_server.bat</b>，看到「SNOWLINE 本地导购服务」窗口后，回到这里点下面的按钮。<br><br>' +
    '<button type="button" id="fitRetry">我已启动，重新检测</button></div>');
}

function fitCheck() {
  return fetch(API_BASE + '/api/tryon/status', { signal: AbortSignal.timeout(2500) })
    .then(r => r.ok ? r.json() : Promise.reject())
    .then(d => { FIT.ready = true; $('fitKeyBox').hidden = d.has_key; return d; })
    .catch(() => { FIT.ready = false; $('fitKeyBox').hidden = true; return null; });
}

function fitSaveKey() {
  const key = $('fitKey').value.trim();
  if (!key) return;
  fetch(API_BASE + '/api/config', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ image_api_key: key })
  }).then(r => r.ok ? r.json() : r.json().then(d => Promise.reject(new Error(d.error || '保存失败'))))
    .then(() => { $('fitKey').value = ''; $('fitKeyHint').textContent = '已保存到本机。现在可以生成了。'; fitCheck(); })
    .catch(e => { $('fitKeyHint').textContent = '保存失败：' + e.message; });
}

function fitRun() {
  if (FIT.busy) return;
  if (!FIT.file) { fitStageHTML('err', '<div class="fit-err">先上传一张全身照。</div>'); return; }
  if (!FIT.ready) { fitNeedService(); return; }
  const idx = Number($('fitSuit').value || 0);
  const suit = SUITS[idx];
  const product = suit['商品图URL'] || '';
  FIT.busy = true;
  $('fitRun').disabled = true;
  $('fitRun').textContent = '生成中…';
  const secs = FIT.mode === 'grid' ? '约 1-2 分钟' : '约 20-40 秒';
  fitStageHTML('loading', `<div class="fit-progress"><p>GENERATING · ${secs}</p>
    <div class="fp-bar"><i></i></div><p>${esc(String(suit['商品名称']).slice(0, 30))}</p></div>`);
  fetch(API_BASE + '/api/tryon', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ person: FIT.file, product: product, mode: FIT.mode })
  }).then(r => r.ok ? r.json() : r.json().then(d => Promise.reject(new Error(d.error || '生成失败'))))
    .then(d => {
      const dl = 'data:image/png;base64,' === d.image.slice(0, 22) ? 'png' : 'jpg';
      fitStage.innerHTML = `<div class="fit-result"><img src="${d.image}" alt="试穿结果">
        <div class="fr-meta"><span>${FIT.mode === 'grid' ? '9 ANGLES' : 'SINGLE SHOT'} · ${d.model || 'AI'} · ${d.seconds || '?'}s</span>
        <a class="fr-dl" href="${d.image}" download="snowline-tryon-${Date.now()}.${dl}">下载图片 ↓</a></div></div>`;
    })
    .catch(e => {
      const msg = /fetch|Failed|Network/i.test(e.message) ? '连不上本地服务，请确认 start_server.bat 正在运行。' : e.message;
      fitStageHTML('err', '<div class="fit-err">' + esc(msg) +
        '<br><br><button type="button" id="fitAgain">重新生成</button></div>');
    })
    .finally(() => { FIT.busy = false; $('fitRun').disabled = false; $('fitRun').textContent = '生成试穿图 →'; });
}
$('fitRun').addEventListener('click', fitRun);
$('fitKeySave').addEventListener('click', fitSaveKey);
$('fitKey').addEventListener('keydown', e => { if (e.key === 'Enter') fitSaveKey(); });
document.addEventListener('click', e => {
  if (e.target.closest('#fitAgain')) fitRun();
  if (e.target.closest('#fitRetry')) fitCheck().then(d => {
    if (d) fitStageHTML('empty', '服务已连接'); else fitNeedService();
  });
});

/* 首屏渲染：目录与筛选条必须在任何异步探测之前先画出来 */
renderChips();
render(true);

/* ── 动效编排 / Motion bootstrap ─────────────────────────
   系统偏好「减少动效」时完全不挂载，页面按静态呈现；
   所有隐藏初态都写在 .js-motion 下，脚本一旦没跑到这里也不会白屏。
   ------------------------------------------------------ */
(function motionBoot(){
  const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduce) { MOTION = false; return; }
  document.documentElement.classList.add('js-motion');

  const panels = Array.from(document.querySelectorAll('.panel'));

  // 入场揭示：进入视口才浮起，只播一次
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver(es => {
      es.forEach(e => {
        if (!e.isIntersecting) return;
        e.target.classList.add('in');
        io.unobserve(e.target);
        if (e.target.contains(document.getElementById('stTotal'))) countStats();
      });
    }, { threshold: .08, rootMargin: '0px 0px -6% 0px' });
    panels.forEach(p => io.observe(p));
  } else {
    panels.forEach(p => p.classList.add('in'));
  }

  // 顶栏与封面：下一帧启动，确保初始态先被渲染出来
  requestAnimationFrame(() => document.body.classList.add('m-in'));
  // 右侧大数字随封面一起滚动到位
  setTimeout(() => tick($('heroCount'), SUITS.length), 640);

  // 概览数字滚动到位（只在第一次进入该板块时跑）
  let statsDone = false;
  function countStats(){
    if (statsDone) return; statsDone = true;
    const minV = tbPrices.length ? Math.round(Math.min(...tbPrices)) : null;
    tick($('stTotal'), SUITS.length);
    tick($('stJD'), jdCount);
    tick($('stPDD'), pddCount);
    if (minV !== null) tick($('stMin'), minV, v => '¥' + v);
  }
  function tick(el, to, fmt){
    if (!el) return;
    const t0 = performance.now(), dur = 900;
    const step = t => {
      const k = Math.min(1, (t - t0) / dur);
      const eased = 1 - Math.pow(1 - k, 3);       // ease-out-cubic：快起慢收
      const v = Math.round(to * eased);
      el.textContent = fmt ? fmt(v) : String(v);
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // 环境层：细雪。数量克制（18），只走 transform，不触发重排
  const sky = document.querySelector('.sky');
  if (sky) {
    const frag = document.createDocumentFragment();
    for (let n = 0; n < 18; n++) {
      const f = document.createElement('b');
      const size = 1.6 + Math.random() * 1.8;
      f.style.left = (Math.random() * 100).toFixed(2) + '%';
      f.style.width = f.style.height = size.toFixed(1) + 'px';
      f.style.opacity = (0.28 + Math.random() * 0.4).toFixed(2);
      f.style.animationDuration = (26 + Math.random() * 22).toFixed(0) + 's';
      f.style.animationDelay = '-' + (Math.random() * 40).toFixed(0) + 's';
      frag.appendChild(f);
    }
    sky.appendChild(frag);
  }
})();

/* ── 模型设置弹层：Key 填在网页里，存在本机 config.json，不进网页也不进 Git ── */
function mkMsg(text, kind) {
  const el = $('mkMsg'); if (!el) return;
  el.textContent = text;
  el.className = 'mk-msg' + (kind ? ' ' + kind : '');
}
function mkOpen() {
  const el = $('mk'); if (!el) return;
  el.hidden = false;
  $('mkMsg').className = 'mk-msg';
  mkRefresh();
}
function mkClose() { const el = $('mk'); if (el) el.hidden = true; }
function mkRefresh() {
  fetch(API_BASE + '/api/health', { signal: AbortSignal.timeout(2500) })
    .then(r => r.ok ? r.json() : Promise.reject())
    .then(d => {
      const st = $('mkLLMSt');
      st.textContent = d.has_llm_key ? '已连接' : '未配置';
      st.className = 'mk-st' + (d.has_llm_key ? ' ok' : '');
      if (d.base_url) $('mkBase').placeholder = d.base_url;
      if (d.model) $('mkModel').placeholder = d.model;
      mkMsg(d.has_llm_key
        ? '本地服务在线 · ' + (d.from_config ? 'Key 来自本机设置' : 'Key 来自 .env') + ' · 模型 ' + (d.model || '—')
        : '本地服务在线，但还没配大模型 Key。填在下面保存，立即生效。');
    })
    .catch(() => {
      const st = $('mkLLMSt');
      st.textContent = '服务未启动'; st.className = 'mk-st';
      mkMsg('本地服务没启动，保存不了 Key。先双击 start_server.bat，再回来填。', 'bad');
    });
  fetch(API_BASE + '/api/tryon/status', { signal: AbortSignal.timeout(2500) })
    .then(r => r.ok ? r.json() : Promise.reject())
    .then(d => {
      const st = $('mkImgSt');
      st.textContent = d.has_key ? '已配置' : '未配置';
      st.className = 'mk-st' + (d.has_key ? ' ok' : '');
    })
    .catch(() => { const st = $('mkImgSt'); st.textContent = '服务未启动'; st.className = 'mk-st'; });
}
function mkSave() {
  const body = {
    llm_api_key: $('mkLLM').value.trim(),
    llm_base_url: $('mkBase').value.trim(),
    llm_model: $('mkModel').value.trim(),
    image_api_key: $('mkImg').value.trim()
  };
  if (!body.llm_api_key && !body.image_api_key) {
    mkMsg('至少填一个大模型或图像模型的 Key。', 'bad'); return;
  }
  const btn = $('mkSave'); btn.disabled = true; btn.textContent = '保存中…';
  fetch(API_BASE + '/api/config', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).then(r => r.ok ? r.json() : r.json().then(d => Promise.reject(new Error(d.error || '保存失败'))))
    .then(d => {
      $('mkLLM').value = ''; $('mkImg').value = '';
      mkMsg('已保存到本机。大模型：' + (d.llm_ready ? '可用' : '未配置') +
            ' · 试衣：' + (d.image_ready ? '可用' : '未配置'), 'good');
      refreshModes(); fitCheck();
    })
    .catch(e => mkMsg('保存失败：' + e.message + '（本地服务启动了吗？）', 'bad'))
    .finally(() => { btn.disabled = false; btn.textContent = '保存到本机'; });
}
(function wireModelSettings() {
  const bind = (id, fn) => { const el = $(id); if (el) el.addEventListener('click', fn); };
  bind('askCfg', mkOpen);
  bind('askMode', mkOpen);
  bind('mkX', mkClose);
  bind('mkSave', mkSave);
  ['mkLLM', 'mkBase', 'mkModel', 'mkImg'].forEach(id => {
    const el = $(id);
    if (el) el.addEventListener('keydown', e => { if (e.key === 'Enter') mkSave(); });
  });
  const overlay = $('mk');
  if (overlay) overlay.addEventListener('click', e => { if (e.target.id === 'mk') mkClose(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { const el = $('mk'); if (el && !el.hidden) mkClose(); }
  });
})();

/* 章节条右侧：探测本地桥接服务状态，避免静态文案误导 */
function refreshModes() {
  fetch(API_BASE + '/api/health', { signal: AbortSignal.timeout(2500) })
    .then(r => r.ok ? r.json() : Promise.reject())
    .then(d => { const el = $('askMode'); if (el) el.textContent = d.mode === 'llm'
        ? 'LLM · ' + (d.model || 'online') : 'LOCAL BRIDGE · 未配 Key'; })
    .catch(() => { const el = $('askMode'); if (el) el.textContent = 'OFFLINE RULE ENGINE'; });
}
refreshModes();
fitCheck().then(d => {
  const el = $('fitMode'); if (!el) return;
  if (!d) { el.textContent = 'NEEDS LOCAL SERVER'; return; }
  el.textContent = d.ready ? 'READY · ' + (d.model || 'AI') : 'SET KEY TO START';
});
__GAME_JS__
</script>
</body>
</html>
"""


def load_game():
    """组装 06 雪场试滑板块。四个文件缺任意一个就整体跳过，保证页面仍可用。

    game_script.js 里引用 window.__SNOWLINE_BG__，因此背景图要单独先定义，
    不能把 JS 里的占位符直接替换成 data URI（那会变成 window."data:..." 语法错误）。
    """
    need = ["game_section.html", "game_style.css", "game_script.js", "game_bg.b64"]
    paths = [os.path.join(BASE, n) for n in need]
    if not all(os.path.exists(p) for p in paths):
        print("  [提示] 未找到完整的 06 板块素材，跳过该板块")
        return ("", "", "")
    with open(paths[1], encoding="utf-8") as f:
        css = f.read()
    with open(paths[0], encoding="utf-8") as f:
        html = f.read()
    with open(paths[2], encoding="utf-8") as f:
        js = f.read()
    with open(paths[3], encoding="utf-8") as f:
        bg = f.read().strip()
    boot = 'window.__SNOWLINE_BG__="data:image/webp;base64,%s";\n' % bg
    return (css, html, boot + js)


def main():
    suits = load_rows(os.path.join(BASE, "ski_suits.csv"))
    prices = load_rows(os.path.join(BASE, "price_compare.csv"))
    gen_at = time.strftime("%Y-%m-%d %H:%M")
    game_css, game_html, game_js = load_game()
    html = (HTML.replace("__GAME_CSS__", game_css)
                .replace("__GAME_HTML__", game_html)
                .replace("__GAME_JS__", game_js)
                .replace("__SUITS__", json.dumps(suits, ensure_ascii=False))
                .replace("__PRICES__", json.dumps(prices, ensure_ascii=False))
                .replace("__GEN_AT__", gen_at))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"OK 已生成 {OUT}（{len(suits)} 款商品 / {len(prices)} 条比价，快照 {gen_at}）")


if __name__ == "__main__":
    main()
