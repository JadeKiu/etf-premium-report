# -*- coding: utf-8 -*-
"""
ETF 溢价率 Web 报告 - Flask 云端版
部署到腾讯云 SCF / 任意支持 WSGI 的云平台
"""

import requests
import re
import datetime
from flask import Flask, Response

app = Flask(__name__)

# ── 目标 ETF 代码列表 ──────────────────────────────────────────────
ETF_CODES = ["159655", "513650", "513500", "159501", "513390", "159696", "518850"]
SP500_ETF_CODES   = {"159655", "513650", "513500"}
NASDAQ_ETF_CODES  = {"159501", "513390", "159696"}
SINA_FUTURES_API = "http://hq.sinajs.cn/list=hf_ES,hf_NQ"

# ════════════════════════════════════════════════════════════════════
#  数据获取（来自原脚本）
# ════════════════════════════════════════════════════════════════════

def get_exchange(code):
    return "sh" if code.startswith("5") else "sz"

def fetch_all_etf_data_tencent(codes):
    symbols = [f"{get_exchange(c)}{c}" for c in codes]
    query = ",".join(symbols)
    url = f"http://qt.gtimg.cn/q={query}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "http://gu.qq.com/"
    }
    results = []
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.encoding = "gbk"
        lines = [ln for ln in resp.text.strip().split("\n") if ln.strip()]
        for code, line in zip(codes, lines):
            try:
                inner = line.split("=", 1)[1].strip().strip('";').strip('"')
                parts = inner.split("~")
                name = parts[1] if len(parts) > 1 else f"ETF{code}"
                price_str = parts[3] if len(parts) > 3 else ""
                price = float(price_str) if price_str else None
                iopv_rt_str  = parts[78] if len(parts) > 78 else ""
                iopv_yes_str = parts[81] if len(parts) > 81 else ""
                iopv, iopv_source = None, "-"
                if iopv_rt_str and iopv_rt_str not in ("", "0", "0.0000"):
                    iopv = round(float(iopv_rt_str), 4); iopv_source = "实时估算"
                elif iopv_yes_str and iopv_yes_str not in ("", "0", "0.0000"):
                    iopv = round(float(iopv_yes_str), 4); iopv_source = "昨日净值"
                premium_rate = round((price - iopv) / iopv * 100, 4) if price and iopv and iopv > 0 else None
                results.append({"code": code, "name": name, "price": price,
                                "iopv": iopv, "iopv_source": iopv_source,
                                "premium_rate": premium_rate, "error": ""})
            except Exception as e:
                results.append({"code": code, "name": f"ETF{code}", "price": None,
                                "iopv": None, "iopv_source": "-",
                                "premium_rate": None, "error": str(e)})
    except Exception as e:
        for code in codes:
            results.append({"code": code, "name": f"ETF{code}", "price": None,
                            "iopv": None, "iopv_source": "-",
                            "premium_rate": None, "error": f"接口请求失败: {e}"})
    return results

def fetch_futures_data_sina():
    result = {
        "sp500":    {"name": None, "latest": None, "prev_close": None, "change": None, "change_pct": None, "time": None, "date": None},
        "nasdaq100": {"name": None, "latest": None, "prev_close": None, "change": None, "change_pct": None, "time": None, "date": None},
        "error": ""
    }
    try:
        headers = {"Referer": "http://finance.sina.com.cn"}
        resp = requests.get(SINA_FUTURES_API, headers=headers, timeout=10)
        resp.encoding = "gbk"; resp.raise_for_status()
        for line in [ln.strip() for ln in resp.text.strip().split("\n") if ln.strip()]:
            match = re.search(r'hq_str_(hf_\w+)="([^"]*)"', line)
            if not match: continue
            sc = match.group(1); data_str = match.group(2)
            if not data_str: continue
            fields = data_str.split(",")
            if len(fields) < 14: continue
            try:
                latest    = float(fields[0]) if fields[0] else None
                prev_close = float(fields[7]) if fields[7] else None
                name       = fields[13] if len(fields) > 13 else sc
                fetch_time = fields[6]  if len(fields) > 6  else ""
                fetch_date = fields[12] if len(fields) > 12 else ""
                change    = round(latest - prev_close, 4) if latest is not None and prev_close is not None and prev_close > 0 else None
                change_pct = round(change / prev_close * 100, 4) if change is not None and prev_close else None
                key = "sp500" if sc == "hf_ES" else "nasdaq100" if sc == "hf_NQ" else None
                if key:
                    result[key] = {"name": name, "latest": latest, "prev_close": prev_close,
                                   "change": change, "change_pct": change_pct,
                                   "time": fetch_time, "date": fetch_date}
            except (ValueError, IndexError): pass
        if result["sp500"]["change_pct"] is None and result["nasdaq100"]["change_pct"] is None:
            result["error"] = "未能获取任何期货数据"
    except Exception as e:
        result["error"] = str(e)
    return result

# ════════════════════════════════════════════════════════════════════
#  HTML 模板
# ════════════════════════════════════════════════════════════════════

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ETF溢价率 {timestamp} 实时</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: "Microsoft YaHei","PingFang SC",Arial,sans-serif; background:#0d1117; color:#e6edf3; min-height:100vh; padding:20px; }}
.container {{ max-width:1100px; margin:0 auto; }}
.header {{ display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; margin-bottom:18px; }}
.header h1 {{ font-size:22px; font-weight:700; color:#58a6ff; letter-spacing:1px; }}
.header h1 span {{ font-size:14px; color:#8b949e; font-weight:400; margin-left:10px; }}
.last-updated {{ font-size:13px; color:#8b949e; background:#161b22; border:1px solid #30363d; border-radius:8px; padding:6px 14px; }}
.last-updated .ts {{ color:#58a6ff; font-weight:600; }}
.btn {{ background:#238636; color:#fff; border:none; border-radius:8px; padding:8px 18px; font-size:13px; cursor:pointer; font-family:inherit; transition:background .2s; }}
.btn:hover {{ background:#2ea043; }}
.countdown-bar {{ height:3px; background:#1f6feb; border-radius:2px; margin-bottom:18px; width:0%; transition:width 1s linear; }}
.futures-banner {{ display:flex; gap:16px; margin-bottom:18px; flex-wrap:wrap; }}
.futures-chip {{ background:#161b22; border:1px solid #30363d; border-radius:10px; padding:10px 18px; }}
.futures-chip .label {{ font-size:12px; color:#8b949e; }}
.futures-chip .val {{ font-size:20px; font-weight:700; }}
.futures-chip .price {{ font-size:11px; color:#8b949e; margin-top:3px; }}
.up {{ color:#f85149; }} .down {{ color:#3fb950; }} .flat {{ color:#8b949e; }}
.error-msg {{ background:#3d1418; border:1px solid #f85149; border-radius:8px; padding:12px 16px; margin-bottom:14px; color:#f85149; font-size:13px; }}
table {{ width:100%; border-collapse:collapse; border-radius:12px; overflow:hidden; box-shadow:0 4px 24px rgba(0,0,0,.4); }}
thead tr {{ background:#1c2128; }}
th {{ padding:11px 8px; font-size:12px; font-weight:600; color:#8b949e; text-align:center; border-bottom:1px solid #30363d; white-space:nowrap; }}
td {{ padding:9px 8px; font-size:13px; text-align:center; border-bottom:1px solid #21262d; color:#c9d1d9; }}
tr:last-child td {{ border-bottom:none; }}
tbody tr:nth-child(even) td {{ background:#161b22; }}
tbody tr:nth-child(odd) td {{ background:#0d1117; }}
tbody tr:hover td {{ background:#1c2128 !important; }}
td.pos {{ color:#f85149; font-weight:700; }}
td.neg {{ color:#3fb950; font-weight:700; }}
td.flat {{ color:#8b949e; }}
td.src {{ font-size:11px; color:#6e7681; }}
td.prem,td.fut,td.diff {{ font-weight:700; }}
td.status {{ font-weight:700; font-size:13px; }}
td.status.pos {{ color:#f85149; }} td.status.neg {{ color:#3fb950; }} td.status.flat {{ color:#8b949e; }}
tr.futures-row td {{ background:#161b22 !important; border-top:1px dashed #30363d; font-size:12px; }}
tr.futures-row.alt td {{ background:#0d1117 !important; }}
td.futures-label {{ text-align:left; font-weight:700; color:#58a6ff; padding-left:16px; }}
.notes {{ margin-top:18px; font-size:11px; color:#484f58; display:flex; flex-wrap:wrap; gap:6px 16px; padding:0 4px; }}
.desc-item::before {{ content:"• "; color:#30363d; }}
@keyframes flash-up {{ 0%,100%{{background:#0d1117}} 50%{{background:#1a3a1a}} }}
@keyframes flash-down {{ 0%,100%{{background:#0d1117}} 50%{{background:#3a1a1a}} }}
.flash-up {{ animation:flash-up .6s ease-in-out; }}
.flash-down {{ animation:flash-down .6s ease-in-out; }}
</style>
</head>
<body>
<div class="container">
<div class="header">
  <h1>📡 A股ETF溢价率实时报告<span>含美股期货</span></h1>
  <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
    <span class="auto-badge" id="autoBadge" style="font-size:12px;background:#1f6feb;color:#fff;border-radius:20px;padding:4px 12px;display:none;">🔄 自动刷新中</span>
    <span class="last-updated">抓取时间：<span class="ts" id="ts">{timestamp}</span></span>
    <button class="btn" id="btnRefresh" onclick="doRefresh()">🔄 手动刷新</button>
    <button class="btn" id="btnAuto" onclick="toggleAuto()" style="background:#da3633;">⏸ 关闭自动刷新</button>
  </div>
</div>
<div class="countdown-bar" id="countdownBar"></div>
<div class="futures-banner">
  <div class="futures-chip">
    <div>
      <div class="label">标普500期货</div>
      <div class="val {sp500_cls}">{sp500_str}</div>
      <div class="price">最新 {sp500_price} &nbsp;|&nbsp; 行情 {sp500_time}</div>
    </div>
  </div>
  <div class="futures-chip">
    <div>
      <div class="label">纳斯达克100期货</div>
      <div class="val {nasdaq_cls}">{nasdaq_str}</div>
      <div class="price">最新 {nasdaq_price} &nbsp;|&nbsp; 行情 {nasdaq_time}</div>
    </div>
  </div>
</div>
{error_html}
<table>
<thead><tr><th>ETF代码</th><th>ETF名称</th><th>场内价格（元）</th><th>IOPV（元）</th><th>IOPV来源</th><th>溢价率（%）</th><th>状态</th><th>期货涨跌幅（%）</th><th>溢价-期货差值（%）</th></tr></thead>
<tbody id="etfBody">
{etf_rows}
{futures_rows}
</tbody>
</table>
<div class="notes">
  <span class="desc-item">溢价为红</span>
  <span class="desc-item">折价为绿</span>
  <span class="desc-item">平价（±0.5%内）正常显示</span>
  <span class="desc-item">溢价-期货差值 > 0 → 跑赢期货</span>
  <span class="desc-item">溢价-期货差值 < 0 → 跑输期货</span>
  <span class="desc-item">ETF：腾讯财经 / 期货：新浪财经</span>
</div>
</div>
<script>
let autoInterval=null, countdownTimer=null, remaining=60, INTERVAL=60;
function toggleAuto(){{
  const btn=document.getElementById("btnAuto"), badge=document.getElementById("autoBadge"), bar=document.getElementById("countdownBar");
  if(autoInterval){{
    clearInterval(autoInterval); clearInterval(countdownTimer); autoInterval=null; countdownTimer=null;
    btn.textContent="▶ 开启自动刷新"; btn.style.background="#238636";
    badge.style.display="none"; bar.classList.remove("on"); bar.style.width="0%";
  }} else {{
    btn.textContent="⏸ 关闭自动刷新"; btn.style.background="#da3633";
    badge.style.display="inline"; bar.classList.add("on"); remaining=INTERVAL;
    countdownTimer=setInterval(()=>{{remaining--; if(remaining<=0)remaining=INTERVAL; document.getElementById("countdownBar").style.width=((INTERVAL-remaining)/INTERVAL*100)+"%";}},1000);
    autoInterval=setInterval(()=>{{location.reload();}},INTERVAL*1000);
  }}
}}
function doRefresh(){{
  const rows=document.querySelectorAll("#etfBody tr:not(.futures-row)");
  rows.forEach(r=>{{
    const c=r.querySelector(".prem");
    if(!c)return;
    const cls=c.classList.contains("pos")?"flash-up":c.classList.contains("neg")?"flash-down":"";
    if(cls){{r.classList.add(cls);setTimeout(()=>r.classList.remove(cls),700);}}
  }});
  location.reload();
}}
toggleAuto();
</script>
</body>
</html>"""

# ════════════════════════════════════════════════════════════════════
#  Flask 路由
# ════════════════════════════════════════════════════════════════════

def row_html(item, sp, nq):
    code   = item["code"]
    name   = item.get("name", "")
    price  = item.get("price")
    iopv   = item.get("iopv")
    source = item.get("iopv_source", "-")
    prem   = item.get("premium_rate")

    if code in SP500_ETF_CODES:   fut_pct = sp["change_pct"]
    elif code in NASDAQ_ETF_CODES: fut_pct = nq["change_pct"]
    else:                          fut_pct = None
    diff = round(prem - fut_pct, 2) if (prem is not None and fut_pct is not None) else None

    if prem is not None:
        if prem > 0.5:    status_txt, status_cls = "溢价", "pos"
        elif prem < -0.5: status_txt, status_cls = "折价", "neg"
        else:             status_txt, status_cls = "平价", "flat"
    else:
        status_txt, status_cls = "—", "flat"

    def cell(val, cls=""): return f'<td class="{cls}">{val}</td>'
    return (f"<tr>"
            f"{cell(code,'')}{cell(name,'')}"
            f"{cell(f'{price:.4f}' if price else '获取失败','')}"
            f"{cell(f'{iopv:.4f}' if iopv else '获取失败','')}"
            f"{cell(source,'src')}"
            f"{cell(f'{prem:+.2f}%' if prem is not None else 'N/A','prem '+status_cls)}"
            f"{cell(status_txt,'status '+status_cls)}"
            f"{cell(f'{fut_pct:+.2f}%' if fut_pct is not None else '—','fut')}"
            f"{cell(f'{diff:+.2f}%' if diff is not None else '—','diff')}"
            f"</tr>")

@app.route("/")
def index():
    etf_data = fetch_all_etf_data_tencent(ETF_CODES)
    futures  = fetch_futures_data_sina()
    sp  = futures["sp500"]
    nq  = futures["nasdaq100"]
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sp_str  = f"{sp['change_pct']:+.2f}%"  if sp["change_pct"]  is not None else "获取失败"
    nq_str  = f"{nq['change_pct']:+.2f}%" if nq["change_pct"] is not None else "获取失败"
    sp_price = f"{sp['latest']:.3f}"  if sp["latest"]  is not None else "—"
    nq_price = f"{nq['latest']:.3f}" if nq["latest"]  is not None else "—"
    sp_cls   = "up" if (sp["change_pct"] or 0) > 0 else "down" if (sp["change_pct"] or 0) < 0 else "flat"
    nq_cls   = "up" if (nq["change_pct"] or 0) > 0 else "down" if (nq["change_pct"] or 0) < 0 else "flat"

    etf_rows = "\n".join(row_html(it, sp, nq) for it in etf_data)
    futures_rows = (
        f'<tr class="futures-row"><td colspan="2" class="futures-label">标普500期货</td>'
        f'<td>{sp_price}</td><td>{sp["prev_close"] or "—"}</td><td>{sp["change"] or "—"}</td>'
        f'<td class="prem">{sp_str}</td><td>{sp["time"] or "—"}</td><td class="fut">{sp_str}</td><td></td></tr>'
        f'<tr class="futures-row alt"><td colspan="2" class="futures-label">纳斯达克100期货</td>'
        f'<td>{nq_price}</td><td>{nq["prev_close"] or "—"}</td><td>{nq["change"] or "—"}</td>'
        f'<td class="prem">{nq_str}</td><td>{nq["time"] or "—"}</td><td class="fut">{nq_str}</td><td></td></tr>'
    )

    html = HTML_TEMPLATE.format(
        timestamp=now_str,
        sp500_str=sp_str, sp500_cls=sp_cls, sp500_price=sp_price, sp500_time=sp["time"] or "—",
        nasdaq_str=nq_str, nasdaq_cls=nq_cls, nasdaq_price=nq_price, nasdaq_time=nq["time"] or "—",
        error_html=f'<div class="error-msg">⚠️ {futures["error"]}</div>' if futures.get("error") else "",
        etf_rows=etf_rows,
        futures_rows=futures_rows,
    )
    return Response(html, mimetype="text/html; charset=utf-8")

@app.route("/health")
def health():
    return "OK", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=18765)
