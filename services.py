import time
import random
import json
import os
import socket
import struct
import requests
from datetime import datetime, timedelta, timezone

DATA_FILE = "trips.json"


class OpenRouterService:
    API_KEY = "sk-or-*********************"
    MODEL = "*"
    BASE_URL = "*"

    @staticmethod
    def _send_request(messages):
        headers = {
            "Authorization": f"Bearer {OpenRouterService.API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8550",
            "X-Title": "BudgetTripPlanner"
        }
        data = {
            "model": OpenRouterService.MODEL,
            "messages": messages,
            "temperature": 0.7,
        }
        try:
            response = requests.post(OpenRouterService.BASE_URL, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content']
        except Exception as e:
            return f"AI 连接失败: {str(e)}"

    @staticmethod
    def chat_with_ai(current_trip, user_message, chat_history):
        """普通聊天 + 意图识别"""
        trip_summary = (
            f"当前行程：{current_trip.get('origin')}->{current_trip.get('dest')}, "
            f"{current_trip.get('date')}, 总预算{current_trip.get('total_budget')}元。\n"
            f"预算分配：交通{current_trip['ratios']['trans']}%, 住宿{current_trip['ratios']['stay']}%, 餐饮{current_trip['ratios']['food']}%\n"
            f"状态：{'已锁定' if current_trip.get('locked') else '未锁定'}。"
        )

        protocol_instruction = (
            "\n【重要指令】\n"
            "1. 请先用中文回答用户问题，解释建议理由。\n"
            "2. 若需修改预算，请在回答末尾附带 JSON（包裹在 @@ACTION@@ 中）：\n"
            "@@ACTION@@\n"
            "{\"total_budget\": 整数, \"ratios\": {\"trans\": 整数, \"stay\": 整数, \"food\": 整数}}\n"
            "@@ACTION@@\n"
            "3. 若行程锁定，请忽略修改指令。"
        )

        system_prompt = {
            "role": "system",
            "content": f"你是一个专业的旅行助手。{trip_summary}{protocol_instruction}"
        }
        messages = [system_prompt] + chat_history + [{"role": "user", "content": user_message}]
        return OpenRouterService._send_request(messages)

    @staticmethod
    def get_trip_suggestion(current_trip):
        """获取建议（返回 JSON）"""
        trip_summary = f"{current_trip.get('origin')}->{current_trip.get('dest')}, 总预算{current_trip.get('total_budget')}元。"
        system_prompt = {
            "role": "system",
            "content": (
                "你是一个精算的旅行预算师。请根据行程给出优化方案。\n"
                "**必须且只能返回纯 JSON**，格式如下：\n"
                "{\n"
                "  \"total_budget\": 整数(建议总预算),\n"
                "  \"ratios\": {\"trans\": 整数, \"stay\": 整数, \"food\": 整数} (和为100),\n"
                "  \"reason\": \"详细的优化思路和理由(50字以上)\"\n"
                "}"
            )
        }
        user_prompt = {"role": "user", "content": f"{trip_summary} 请优化预算结构。"}
        response_text = OpenRouterService._send_request([system_prompt, user_prompt])
        try:
            clean_text = response_text.replace("```json", "").replace("```", "").strip()
            return json.loads(clean_text)
        except:
            return None


class AmapService:
    API_KEY = "*"
    SECURITY_CODE = "*"

    @staticmethod
    def generate_route_map(origin, dest, transport_mode="自驾"):
        """生成包含天气、定位、公交检查的全功能地图 HTML"""

        plugins = "AMap.Driving,AMap.Transfer,AMap.Weather,AMap.Geolocation,AMap.LineSearch,AMap.CitySearch"

        plan_js = ""
        if transport_mode in ["高铁", "飞机", "巴士"]:
            plan_js = f"""
            var transferOption = {{
                map: map, nightflag: true, city: '{origin}', cityd: '{dest}',
                policy: AMap.TransferPolicy.LEAST_TIME, panel: "route-results"
            }};
            var transfer = new AMap.Transfer(transferOption);
            transfer.search([{{keyword: '{origin}'}}, {{keyword: '{dest}'}}], function(status, result) {{
                if(status==='complete') {{ logInfo('✅ 公交/跨城路线规划完成'); checkBusStatus(); }}
                else {{ logInfo('❌ 规划失败: ' + JSON.stringify(result)); }}
            }});
            """
        else:
            plan_js = f"""
            var drivingOption = {{ map: map, panel: "route-results" }};
            var driving = new AMap.Driving(drivingOption);
            driving.search([{{keyword: '{origin}'}}, {{keyword: '{dest}'}}], function(status, result) {{
                if(status==='complete') {{ logInfo('✅ 驾车路线规划完成'); }}
                else {{ logInfo('❌ 驾车规划失败'); }}
            }});
            """

        html_content = f"""
<!doctype html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="initial-scale=1.0, user-scalable=no, width=device-width">
    <title>智能行程: {origin} -> {dest}</title>
    <style>
        html, body, #container {{ width: 100%; height: 100%; margin: 0; font-family: 'Segoe UI', sans-serif; }}
        #panel {{
            position: fixed; top: 10px; right: 10px; width: 300px; max-height: 85%;
            background: #fff; box-shadow: 0 4px 12px rgba(0,0,0,0.15); border-radius: 8px;
            overflow-y: auto; z-index: 999; display: flex; flex-direction: column;
        }}
        #weather-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white; padding: 15px; border-radius: 8px 8px 0 0;
        }}
        .temp {{ font-size: 32px; font-weight: bold; }}
        .weather-info {{ font-size: 14px; opacity: 0.9; }}
        #ai-suggestion {{
            background: #fff3cd; color: #856404; padding: 10px 15px;
            border-bottom: 1px solid #eee; font-size: 13px; display: none;
        }}
        #route-results {{ flex: 1; overflow-y: auto; }}
        #status-bar {{
            position: fixed; bottom: 0; left: 0; right: 0;
            background: rgba(0,0,0,0.7); color: white; padding: 5px 10px; font-size: 12px; z-index: 1000;
        }}
    </style>
    <script type="text/javascript">
        window._AMapSecurityConfig = {{ securityJsCode: '{AmapService.SECURITY_CODE}' }}
    </script>
    <script type="text/javascript" src="https://webapi.amap.com/maps?v=2.0&key={AmapService.API_KEY}&plugin={plugins}"></script>
</head>
<body>
<div id="container"></div>
<div id="panel">
    <div id="weather-card">
        <div>📍 目的地：{dest}</div>
        <div style="display:flex; align-items:center; justify-content:space-between; margin-top:5px;">
            <span class="temp" id="w-temp">--°</span>
            <div class="weather-info"><div id="w-weather">查询中...</div><div id="w-wind">--</div></div>
        </div>
    </div>
    <div id="ai-suggestion">💡 分析中...</div>
    <div id="route-results"></div>
</div>
<div id="status-bar">地图初始化...</div>
<script type="text/javascript">
    var map = new AMap.Map("container", {{ resizeEnable: true, zoom: 11 }});
    function logInfo(msg) {{ document.getElementById('status-bar').innerText = msg; console.log(msg); }}

    
    var geolocation = new AMap.Geolocation({{ enableHighAccuracy: true, timeout: 5000, position: 'RB', zoomToAccuracy: true }});
    map.addControl(geolocation);
    geolocation.getCurrentPosition(function(status, result){{
        if(status=='complete') logInfo('✅ 定位成功: ' + result.formattedAddress);
        else {{
            var citySearch = new AMap.CitySearch();
            citySearch.getLocalCity(function(status, result) {{ if(status==='complete') logInfo('⚠️ IP定位城市: ' + result.city); }});
        }}
    }});

    
    var weather = new AMap.Weather();
    weather.getLive('{dest}', function(err, data) {{
        if (!err) {{
            document.getElementById('w-temp').innerText = data.temperature + "°";
            document.getElementById('w-weather').innerText = data.weather;
            document.getElementById('w-wind').innerText = data.windDirection + "风 " + data.windPower + "级";
            generateAdvice(data);
        }}
    }});

    
    function generateAdvice(wData) {{
        var tips = [];
        var h = new Date().getHours();
        if (wData.weather.includes('雨')) tips.push("🌧️ 目的地有雨，记得带伞。");
        if (wData.temperature > 30) tips.push("☀️ 气温高，注意防晒。");
        if (wData.temperature < 10) tips.push("🧥 气温低，多穿衣服。");
        if (h >= 22 || h <= 5) tips.push("🌙 深夜出行，请注意公交可能停运。");

        if (tips.length > 0) {{
            var div = document.getElementById('ai-suggestion');
            div.style.display = 'block';
            div.innerHTML = '💡 <b>出行小贴士：</b><br>' + tips.join('<br>');
        }}
    }}

    function checkBusStatus() {{
        var h = new Date().getHours();
        if (h >= 22) generateAdvice({{weather:"", temperature:20}}); 
    }}

    
    {plan_js}
</script>
</body>
</html>
        """

        path = os.path.abspath("trip_route_map.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(html_content)
        return path


class TimeService:
    @staticmethod
    def get_beijing_time():
        beijing_timezone = timezone(timedelta(hours=8))
        try:
            ntp_server = "time.windows.com"
            client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            client.settimeout(1.0)
            data = b'\x1b' + 47 * b'\0'
            client.sendto(data, (ntp_server, 123))
            data, address = client.recvfrom(1024)
            if data:
                t = struct.unpack('!12I', data)[10]
                t -= 2208988800
                dt = datetime.fromtimestamp(t, timezone.utc).astimezone(beijing_timezone)
                return dt
        except:
            pass
        return datetime.now(beijing_timezone)

    @staticmethod
    def format_date(dt):
        return dt.strftime("%Y-%m-%d")


class TripDataManager:
    @staticmethod
    def load_trips():
        if not os.path.exists(DATA_FILE):
            return []
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return []

    @staticmethod
    def save_trips(trips):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(trips, f, ensure_ascii=False, indent=2)

    @staticmethod
    def get_trip_by_id(trip_id):
        trips = TripDataManager.load_trips()
        for t in trips:
            if t['id'] == trip_id:
                return t
        return None

    @staticmethod
    def delete_trip(trip_id):
        trips = TripDataManager.load_trips()
        new_trips = [t for t in trips if t['id'] != trip_id]
        TripDataManager.save_trips(new_trips)

    @staticmethod
    def upsert_trip(trip_data):
        trips = TripDataManager.load_trips()
        for index, t in enumerate(trips):
            if t['id'] == trip_data['id']:
                trips[index] = trip_data
                TripDataManager.save_trips(trips)
                return
        trips.insert(0, trip_data)
        TripDataManager.save_trips(trips)


class MockAIService:
    @staticmethod
    def plan_budget(origin, dest, days, style, transport_mode):
        time.sleep(0.2)
        base_cost = 2000 if transport_mode == "飞机" else 800
        day_cost = 400 if style == "经济型" else (800 if style == "舒适型" else 2000)
        ratios = {"trans": 40, "stay": 25, "food": 35} if style == "经济型" else (
            {"trans": 30, "stay": 40, "food": 30} if style == "舒适型" else {"trans": 20, "stay": 55, "food": 25})
        total = base_cost + (day_cost * int(days))
        return {"total_budget": total, "ratios": ratios, "advice": f"AI初始化计算完成。"}