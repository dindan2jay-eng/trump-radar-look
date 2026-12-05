import os
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("GEMINI_API_KEY")
RSS_URL = "https://news.google.com/rss/search?q=Trump+(tariff+OR+stock+OR+market+OR+Taiwan+OR+crypto)+when:2d&hl=en-US&gl=US&ceid=US:en"

def fetch_news():
    req = urllib.request.Request(RSS_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_data = resp.read()
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall("./channel/item")[:8]:
        items.append({
            "title": item.findtext("title", ""),
            "link": item.findtext("link", ""),
            "pubDate": item.findtext("pubDate", "")
        })
    return items

def get_available_model():
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    models = [
        m["name"] for m in data.get("models", [])
        if "generateContent" in m.get("supportedGenerationMethods", [])
    ]
    # 優先挑最新且免費額度高的 flash 模型
    flash_models = [m for m in models if "flash" in m.lower() and "tts" not in m.lower() and "image" not in m.lower()]
    chosen = flash_models[-1] if flash_models else models[0]
    print("自動選用模型：", chosen)
    return chosen

def analyze_with_gemini(news_items):
    model_name = get_available_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={API_KEY}"
    prompt = f"""
你是一位毒舌、精準的台灣財經新聞編輯。請閱讀以下最新關於川普的英文財經新聞標題，挑出最具市場影響力或話題性的 6 則，並回傳嚴格的 JSON 陣列。
每個物件必須包含以下欄位：
- "headline_zh": 吸睛的繁體中文金句或白話標題（25字內）
- "impact_zh": 簡短解析這句話為何影響市場（50字內，客觀陳述，不可給買賣建議）
- "sentiment": 只能填 "偏多題材"、"偏空警訊" 或 "嘴砲觀望" 三選一
- "sectors": 陣列，列出 1~3 個可能受關注的領域（如 ["台積電/半導體", "關稅概念股", "比特幣", "美債"]）
- "link": 原始新聞連結
- "pubDate": 原始時間

新聞資料：
{json.dumps(news_items, ensure_ascii=False)}
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print("API 錯誤詳細內容：", e.read().decode("utf-8"))
        raise
    text = res_data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)

def main():
    if not API_KEY:
        raise ValueError("找不到 GEMINI_API_KEY")
    news = fetch_news()
    if not news:
        return
    analyzed = analyze_with_gemini(news)
    tw_time = datetime.now(timezone(timedelta(hours=8))).strftime("%Y/%m/%d %H:%M")
    output = {
        "last_updated": tw_time,
        "items": analyzed
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("更新成功：", tw_time)

if __name__ == "__main__":
    main()
