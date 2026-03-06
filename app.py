# -*- coding: utf-8 -*-
import os
import json
from datetime import datetime
from flask import Flask, render_template_string
import requests
from bs4 import BeautifulSoup
import re

app = Flask(__name__)

# ==================== 香港賽馬會爬蟲 ====================
class HKJCRacingScraper:
    def __init__(self):
        self.base_url = "https://racing.hkjc.com"
        self.results_url = f"{self.base_url}/racing/information/English/Racing/LocalResults.aspx"

    def fetch_today_races(self):
        today = datetime.now().strftime("%Y-%m-%d")
        return self.fetch_races_by_date(today)

    def fetch_races_by_date(self, date_str):
        try:
            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            formatted_date = date_obj.strftime("%d/%m/%Y")
            params = {'RaceDate': formatted_date}
            headers = {'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15'}
            response = requests.get(self.results_url, params=params, headers=headers, timeout=10)
            if response.status_code != 200:
                return self._get_sample_data(date_str)
            soup = BeautifulSoup(response.text, 'html.parser')
            if "No racing today" in response.text:
                return {'races': [], 'date': date_str, 'venue': '今日無賽事'}
            venue_elem = soup.find('span', id='lblVenue')
            venue = venue_elem.text.strip() if venue_elem else "沙田馬場"
            races = []
            race_tables = soup.find_all('table', class_='table_bd')
            for race_no, table in enumerate(race_tables, 1):
                if race_no > 12:
                    break
                race_info = self._parse_race_table(table, race_no)
                if race_info and race_info['horses']:
                    races.append(race_info)
            return {'date': date_str, 'venue': venue, 'races': races, 'race_count': len(races)}
        except Exception as e:
            print(f"Error: {e}")
            return self._get_sample_data(date_str)

    def _parse_race_table(self, table, race_no):
        try:
            title_row = table.find('tr', class_='title')
            title_text = title_row.text.strip() if title_row else ""
            distance = 0
            distance_match = re.search(r'(\d+)m', title_text)
            if distance_match:
                distance = int(distance_match.group(1))
            horses = []
            horse_rows = table.find_all('tr', class_=['odd', 'even'])
            for row in horse_rows:
                horse = self._parse_horse_row(row)
                if horse:
                    horses.append(horse)
            return {'race_no': race_no, 'distance': distance, 'horses': horses}
        except:
            return None

    def _parse_horse_row(self, row):
        try:
            cols = row.find_all('td')
            if len(cols) < 12:
                return None
            horse_link = cols[1].find('a')
            horse_name = horse_link.text.strip() if horse_link else cols[1].text.strip()
            jockey_elem = cols[3].find('a')
            jockey = jockey_elem.text.strip() if jockey_elem else cols[3].text.strip()
            odds_text = cols[11].text.strip()
            try:
                odds = float(odds_text) if odds_text and odds_text != '--' else 0
            except:
                odds = 0
            last_result = cols[2].text.strip()
            return {
                'horse_name': horse_name,
                'draw': self._safe_int(cols[0].text),
                'jockey': jockey,
                'weight': self._safe_int(cols[5].text),
                'rating': self._safe_int(cols[7].text),
                'win_odds': odds,
                'last_result': last_result
            }
        except:
            return None

    def _safe_int(self, text):
        try:
            return int(re.sub(r'[^\d-]', '', text))
        except:
            return 0

    def _get_sample_data(self, date):
        # 當無法抓取時提供示範數據
        return {
            'date': date,
            'venue': '沙田馬場（示範數據）',
            'races': [
                {
                    'race_no': 1,
                    'distance': 1200,
                    'horses': [
                        {'horse_name': '浪漫勇士', 'jockey': '潘頓', 'draw': 3, 'weight': 126, 'rating': 121, 'win_odds': 2.5, 'last_result': '1'},
                        {'horse_name': '金鎗六十', 'jockey': '何澤堯', 'draw': 7, 'weight': 131, 'rating': 125, 'win_odds': 3.2, 'last_result': '1'},
                        {'horse_name': '加州星球', 'jockey': '田泰安', 'draw': 2, 'weight': 123, 'rating': 118, 'win_odds': 5.5, 'last_result': '2'},
                        {'horse_name': '遨遊氣泡', 'jockey': '莫雷拉', 'draw': 1, 'weight': 119, 'rating': 108, 'win_odds': 8.0, 'last_result': '3'},
                        {'horse_name': '永遠美麗', 'jockey': '巴度', 'draw': 5, 'weight': 122, 'rating': 105, 'win_odds': 12.0, 'last_result': '4'},
                    ]
                },
                {
                    'race_no': 2,
                    'distance': 1600,
                    'horses': [
                        {'horse_name': '時時精綵', 'jockey': '潘明輝', 'draw': 6, 'weight': 128, 'rating': 115, 'win_odds': 4.2, 'last_result': '2'},
                        {'horse_name': '美麗同享', 'jockey': '波健士', 'draw': 8, 'weight': 130, 'rating': 112, 'win_odds': 6.5, 'last_result': '3'},
                        {'horse_name': '勇戰神駒', 'jockey': '希威森', 'draw': 2, 'weight': 125, 'rating': 108, 'win_odds': 7.5, 'last_result': '4'},
                    ]
                }
            ]
        }

scraper = HKJCRacingScraper()

# ==================== 評分與預測邏輯 ====================
def calculate_score(horse):
    score = 50
    odds = horse.get('win_odds', 10)
    if odds > 0:
        score += min(30, 30 * (1 / odds) * 5)
    draw = horse.get('draw', 7)
    if 1 <= draw <= 4:
        score += 15
    elif draw >= 11:
        score -= 5
    rating = horse.get('rating', 0)
    if rating > 120:
        score += 20
    elif rating > 110:
        score += 15
    elif rating > 100:
        score += 10
    last = horse.get('last_result', '')
    if last == '1':
        score += 20
    elif last == '2':
        score += 15
    elif last == '3':
        score += 10
    weight = horse.get('weight', 120)
    if weight < 120:
        score += 10
    return max(0, min(100, score))

def get_grade(score):
    if score >= 85: return ('A', '#dc3545')
    if score >= 70: return ('B', '#fd7e14')
    if score >= 55: return ('C', '#ffc107')
    if score >= 40: return ('D', '#28a745')
    return ('E', '#6c757d')

def calculate_probability(horse, score):
    prob = score * 0.7
    odds = horse.get('win_odds', 10)
    if odds > 0:
        prob += min(25, 25 * (1 / odds))
    draw = horse.get('draw', 7)
    if 1 <= draw <= 3:
        prob += 5
    return min(95, round(prob))

def generate_reasons(horse, grade):
    reasons = [f"評級{grade}：{'頂級實力' if grade=='A' else '具爭勝能力' if grade=='B' else '表現穩定' if grade=='C' else '狀態一般' if grade=='D' else '有待證明'}"]
    if horse.get('win_odds', 0) < 3:
        reasons.append('市場熱門')
    elif horse.get('win_odds', 0) > 20 and grade in ['A','B']:
        reasons.append('具值博率')
    if 1 <= horse.get('draw', 0) <= 3:
        reasons.append('檔位有利')
    if horse.get('last_result') == '1':
        reasons.append('上場勝出')
    elif horse.get('last_result') in ['2','3']:
        reasons.append('上場入圍')
    if horse.get('weight', 120) < 120:
        reasons.append('負磅有利')
    return '；'.join(reasons[:3])

def process_race_data(race_data):
    if not race_data or not race_data.get('races'):
        return race_data
    for race in race_data['races']:
        horses = race.get('horses', [])
        for horse in horses:
            score = calculate_score(horse)
            grade, color = get_grade(score)
            prob = calculate_probability(horse, score)
            reasons = generate_reasons(horse, grade)
            horse['score'] = score
            horse['grade'] = grade
            horse['color'] = color
            horse['prob'] = prob
            horse['reasons'] = reasons
            horse['value_bet'] = horse.get('win_odds', 0) > 10 and score > 60
        # 按機率排序
        horses.sort(key=lambda x: x['prob'], reverse=True)
        for idx, h in enumerate(horses, 1):
            h['rank'] = idx
    return race_data

# ==================== Flask 路由 ====================
@app.route('/')
def index():
    # 抓取今日賽事
    race_data = scraper.fetch_today_races()
    # 處理評分與預測
    processed = process_race_data(race_data)

    # 直接將數據嵌入 HTML
    html = f'''
<!DOCTYPE html>
<html lang="zh-HK">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=yes">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <title>香港賽馬AI預測</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            -webkit-tap-highlight-color: transparent;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background: #f5f7fa;
            color: #333;
            line-height: 1.5;
            padding-bottom: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #1e3c72, #2a5298);
            color: white;
            padding: 20px 15px;
            text-align: center;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }}
        .header h1 {{ font-size: 1.8rem; margin-bottom: 5px; }}
        .header p {{ font-size: 0.9rem; opacity: 0.9; }}
        .info-bar {{
            background: white;
            padding: 12px 15px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #e9ecef;
            position: sticky;
            top: 0;
            z-index: 100;
            flex-wrap: wrap;
            gap: 10px;
        }}
        .date-venue {{ display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }}
        .date {{ font-weight: 600; color: #1e3c72; }}
        .venue {{ background: #e9ecef; padding: 4px 10px; border-radius: 20px; font-size: 0.8rem; }}
        .update-time {{ font-size: 0.8rem; color: #6c757d; }}
        .refresh-btn {{
            background: #2a5298; color: white; border: none; width: 44px; height: 44px;
            border-radius: 50%; font-size: 1.3rem; cursor: pointer; box-shadow: 0 2px 8px rgba(42,82,152,0.3);
            transition: transform 0.3s;
        }}
        .refresh-btn:active {{ transform: rotate(180deg); background: #1e3c72; }}
        .race-tabs {{
            display: flex; overflow-x: auto; padding: 10px 15px; background: white;
            gap: 8px; -webkit-overflow-scrolling: touch; border-bottom: 1px solid #e9ecef;
        }}
        .race-tabs::-webkit-scrollbar {{ display: none; }}
        .race-tab {{
            padding: 8px 20px; background: #f0f2f5; border: none; border-radius: 30px;
            white-space: nowrap; font-weight: 500; font-size: 0.95rem; cursor: pointer;
            transition: all 0.2s;
        }}
        .race-tab:active {{ background: #d0d4d8; }}
        .race-tab.active {{ background: #2a5298; color: white; font-weight: 600; box-shadow: 0 2px 8px rgba(42,82,152,0.3); }}
        .container {{ padding: 15px; }}
        .race-card {{
            background: white; border-radius: 16px; padding: 20px; margin-bottom: 20px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.05);
        }}
        .race-header {{
            display: flex; justify-content: space-between; align-items: center;
            margin-bottom: 15px; padding-bottom: 12px; border-bottom: 2px solid #f0f2f5;
        }}
        .race-title {{ font-size: 1.3rem; font-weight: 700; color: #1e3c72; }}
        .race-info {{ background: #e9ecef; padding: 4px 12px; border-radius: 30px; font-size: 0.85rem; }}
        .top3-section {{
            background: linear-gradient(135deg, #fdf6e3, #fff9e6);
            border-radius: 12px; padding: 15px; margin-bottom: 20px; border-left: 4px solid #ffd700;
        }}
        .top3-title {{ font-weight: 700; margin-bottom: 12px; color: #b8860b; font-size: 1.1rem; }}
        .top3-item {{
            display: flex; align-items: center; gap: 12px; padding: 12px 0;
            border-bottom: 1px dashed #ddd;
        }}
        .top3-item:last-child {{ border-bottom: none; }}
        .top3-rank {{ font-size: 2rem; min-width: 45px; text-align: center; }}
        .top3-info {{ flex: 1; }}
        .top3-name {{ font-weight: 700; font-size: 1.1rem; }}
        .rating-badge {{
            display: inline-block; padding: 3px 8px; border-radius: 4px; color: white;
            font-weight: 700; font-size: 0.8rem; margin-left: 5px;
        }}
        .top3-details {{ font-size: 0.8rem; color: #666; }}
        .top3-prob {{
            background: #2a5298; color: white; padding: 4px 12px; border-radius: 30px;
            font-weight: 600; font-size: 1rem; min-width: 65px; text-align: center;
        }}
        .value-badge {{
            background: #28a745; color: white; font-size: 0.7rem; padding: 2px 6px;
            border-radius: 4px; margin-left: 5px;
        }}
        .horses-list {{ margin-top: 15px; }}
        .horse-item {{ padding: 12px 0; border-bottom: 1px solid #f0f2f5; }}
        .horse-item:last-child {{ border-bottom: none; }}
        .horse-header {{
            display: flex; align-items: center; gap: 10px; margin-bottom: 5px;
        }}
        .horse-rank {{ font-weight: 700; color: #6c757d; min-width: 30px; font-size: 1rem; }}
        .horse-name {{ font-weight: 700; flex: 1; font-size: 1rem; }}
        .horse-prob {{ font-weight: 700; color: #2a5298; min-width: 50px; text-align: right; }}
        .horse-stats {{ font-size: 0.85rem; color: #6c757d; margin-left: 40px; margin-bottom: 5px; }}
        .horse-reasons {{
            font-size: 0.85rem; color: #6c757d; margin-top: 6px; padding: 8px 12px;
            background: #f8f9fa; border-radius: 8px; margin-left: 40px;
        }}
        .top3-row {{ background-color: #f0f9ff; border-radius: 8px; padding: 8px; margin-bottom: 5px; }}
        .footer {{ text-align: center; padding: 20px; color: #6c757d; font-size: 0.8rem; }}
        .disclaimer {{ margin-top: 10px; padding: 10px; background: #f8f9fa; border-radius: 8px; }}
        .no-races {{
            text-align: center; padding: 60px 20px; background: white; border-radius: 16px; margin: 20px;
        }}
        .no-races-icon {{ font-size: 4rem; opacity: 0.3; margin-bottom: 15px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🏇 香港賽馬AI預測</h1>
        <p>A-E評級 • 三甲推薦 • 詳細分析</p>
    </div>

    <div class="info-bar">
        <div class="date-venue">
            <span class="date" id="currentDate">{processed.get('date', '')}</span>
            <span class="venue" id="currentVenue">{processed.get('venue', '')}</span>
        </div>
        <div class="update-time" id="updateTime">即時預測</div>
        <button class="refresh-btn" onclick="location.reload()">↻</button>
    </div>

    <div class="race-tabs" id="raceTabs"></div>

    <div class="container" id="raceContent"></div>

    <div id="noRaces" class="no-races" style="display: {'none' if processed.get('races') else 'block'};">
        <div class="no-races-icon">🏇</div>
        <h3>今日沒有賽事</h3>
        <p style="color:#6c757d;">香港賽馬日：通常週三、週日</p>
    </div>

    <div class="footer">
        <p>數據來源：香港賽馬會</p>
        <div class="disclaimer">⚠️ 僅供參考，不構成投注建議</div>
    </div>

    <script>
        const races = {json.dumps(processed.get('races', []), ensure_ascii=False)};
        let currentRace = 0;

        function renderTabs() {{
            let html = '';
            races.forEach((r, i) => {{
                html += `<button class="race-tab ${{i === 0 ? 'active' : ''}}" onclick="showRace(${{i}})">第${{r.race_no}}場</button>`;
            }});
            document.getElementById('raceTabs').innerHTML = html;
        }}

        function showRace(index) {{
            currentRace = index;
            document.querySelectorAll('.race-tab').forEach((tab, i) => {{
                tab.classList.toggle('active', i === index);
            }});
            const race = races[index];
            if (!race) return;
            let html = `<div class="race-card">
                <div class="race-header">
                    <span class="race-title">第 ${{race.race_no}} 場</span>
                    <span class="race-info">${{race.distance}}m 草地</span>
                </div>
                <div class="top3-section">
                    <div class="top3-title">🏆 AI 三甲預測</div>`;
            const medals = ['🥇', '🥈', '🥉'];
            for (let i = 0; i < 3; i++) {{
                const h = race.horses[i];
                if (!h) break;
                html += `<div class="top3-item">
                    <span class="top3-rank">${{medals[i]}}</span>
                    <div class="top3-info">
                        <div><span class="top3-name">${{h.horse_name}}</span>
                        <span class="rating-badge" style="background:${{h.color}}">${{h.grade}}</span>
                        ${{h.value_bet ? '<span class="value-badge">值博</span>' : ''}}</div>
                        <div class="top3-details">${{h.jockey}} | ${{h.draw}}檔 | ${{h.win_odds}}倍</div>
                    </div>
                    <span class="top3-prob">${{h.prob}}%</span>
                </div>`;
            }}
            html += `</div><div class="horses-list">`;
            race.horses.forEach((h, idx) => {{
                const rank = idx + 1;
                html += `<div class="horse-item ${{rank <= 3 ? 'top3-row' : ''}}">
                    <div class="horse-header">
                        <span class="horse-rank">#${{rank}}</span>
                        <span class="horse-name">${{h.horse_name}}
                        <span class="rating-badge" style="background:${{h.color}}">${{h.grade}}</span>
                        ${{h.value_bet ? '<span class="value-badge">值博</span>' : ''}}</span>
                        <span class="horse-prob">${{h.prob}}%</span>
                    </div>
                    <div class="horse-stats">${{h.jockey}} | ${{h.draw}}檔 | ${{h.weight}}磅 | ${{h.win_odds}}倍</div>
                    <div class="horse-reasons">💡 ${{h.reasons}}</div>
                </div>`;
            }});
            html += '</div></div>';
            document.getElementById('raceContent').innerHTML = html;
        }}

        if (races.length > 0) {{
            document.getElementById('noRaces').style.display = 'none';
            renderTabs();
            showRace(0);
        }} else {{
            document.getElementById('noRaces').style.display = 'block';
        }}
    </script>
</body>
</html>
    '''
    return html

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
