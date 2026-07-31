import flet as ft
import threading
import time
import uuid
import webbrowser
import json
from datetime import datetime
from services import MockAIService, TripDataManager, TimeService, AmapService, OpenRouterService
from components import trip_card, chat_message_bubble

PRESET_IMAGES = [
    "https://images.unsplash.com/photo-1493976040374-85c8e12f0c0e?w=400&q=80",
    "https://images.unsplash.com/photo-1476514525535-07fb3b4ae5f1?w=400&q=80",
    "https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=400&q=80",
    "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?w=400&q=80",
    "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=400&q=80",
    "https://images.unsplash.com/photo-1513635269975-59663e0ac1ad?w=400&q=80",
]


def view_splash(page: ft.Page):
    pb = ft.ProgressBar(width=200, color=ft.Colors.BLUE, bgcolor=ft.Colors.BLUE_900, value=0)
    status_text = ft.Text("正在初始化...", color=ft.Colors.WHITE70, size=12)

    def animate_loading():
        time.sleep(0.5)
        for i in range(1, 101):
            pb.value = i / 100
            if status_text.page: status_text.update(); pb.update()
            time.sleep(0.01)
        time.sleep(0.1)
        page.go("/list")

    threading.Thread(target=animate_loading, daemon=True).start()
    return ft.View("/", controls=[ft.Container(expand=True, bgcolor="#111827", alignment=ft.alignment.center,
                                               content=ft.Column(
                                                   [ft.Container(bgcolor=ft.Colors.BLUE, padding=20, border_radius=25,
                                                                 content=ft.Icon(ft.icons.SEND, color=ft.Colors.WHITE,
                                                                                 size=60)), ft.Container(height=20),
                                                    ft.Text("旅行预算规划助手", size=32, weight=ft.FontWeight.BOLD,
                                                            color=ft.Colors.WHITE),
                                                    ft.Text("简洁 · 便捷 · 强大", size=14, color=ft.Colors.BLUE_200),
                                                    ft.Container(height=150), pb, ft.Container(height=10), status_text],
                                                   horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                   alignment=ft.MainAxisAlignment.CENTER))], padding=0)


def view_trip_list(page: ft.Page):
    trips_grid = ft.GridView(expand=True, runs_count=5, max_extent=400, child_aspect_ratio=1.5, spacing=20,
                             run_spacing=20)
    tabs_control = ft.Tabs(selected_index=0, tabs=[ft.Tab("全部"), ft.Tab("即将开始"), ft.Tab("已结束")],
                           on_change=lambda e: load_trips())
    search_field = ft.TextField(prefix_icon=ft.icons.SEARCH, hint_text="搜索行程...", border_radius=15,
                                bgcolor=ft.Colors.WHITE, border_width=0, text_size=14,
                                on_change=lambda e: load_trips(e.control.value))

    def toggle_theme(e):
        page.theme_mode = ft.ThemeMode.DARK if page.theme_mode == ft.ThemeMode.LIGHT else ft.ThemeMode.LIGHT
        e.control.icon = ft.icons.DARK_MODE if page.theme_mode == ft.ThemeMode.LIGHT else ft.icons.LIGHT_MODE
        page.update()

    def load_trips(keyword=""):
        all_trips = TripDataManager.load_trips()
        current_tab_idx = tabs_control.selected_index
        keyword = search_field.value if search_field.value else ""
        trips_grid.controls.clear()
        if not all_trips: trips_grid.controls.append(ft.Container(content=ft.Column(
            [ft.Icon(ft.icons.SENTIMENT_DISSATISFIED, size=50, color=ft.Colors.GREY),
             ft.Text("暂无行程，点击 + 创建", color=ft.Colors.GREY)], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                                                                  alignment=ft.alignment.center, padding=50))
        for t in all_trips:
            if keyword.lower() not in t['title'].lower() and keyword.lower() not in t['dest'].lower(): continue
            status = t.get('status', 'UPCOMING')
            if current_tab_idx == 1 and status == "COMPLETED": continue
            if current_tab_idx == 2 and status != "COMPLETED": continue
            trips_grid.controls.append(
                trip_card(t, on_click_action=lambda e, trip_id=t['id']: page.go(f"/detail?id={trip_id}")))
        if trips_grid.page: trips_grid.update()

    load_trips()
    return ft.View("/list", bgcolor=ft.Colors.GREY_100, controls=[ft.Container(padding=20, expand=True,
                                                                               content=ft.Column([ft.Row(
                                                                                   [ft.Text("我的行程", size=28,
                                                                                            weight=ft.FontWeight.BOLD,
                                                                                            color=ft.Colors.BLACK),
                                                                                    ft.IconButton(
                                                                                        icon=ft.icons.DARK_MODE if page.theme_mode == ft.ThemeMode.LIGHT else ft.icons.LIGHT_MODE,
                                                                                        icon_color=ft.Colors.BLACK54,
                                                                                        tooltip="切换亮色/深色模式",
                                                                                        on_click=toggle_theme
                                                                                    ),
                                                                                    ft.IconButton(ft.icons.ADD_CIRCLE,
                                                                                                  icon_color=ft.Colors.BLUE,
                                                                                                  icon_size=40,
                                                                                                  on_click=lambda
                                                                                                      _: page.go(
                                                                                                      "/detail"))],
                                                                                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                                                                                  search_field,
                                                                                                  tabs_control,
                                                                                                  trips_grid]))])


def view_trip_detail(page: ft.Page, trip_id=None):
    existing_trip = TripDataManager.get_trip_by_id(trip_id) if trip_id else None
    is_locked = existing_trip.get('locked', False) if existing_trip else False

    default_origin = existing_trip.get('origin', "上海") if existing_trip else "上海"
    default_dest = existing_trip.get('dest', "北京") if existing_trip else "北京"
    default_days = existing_trip.get('days', 5) if existing_trip else 5
    default_trans = existing_trip.get('transport', "自驾") if existing_trip else "自驾"
    default_budget = str(existing_trip.get('total_budget', 15000)) if existing_trip else "15000"
    default_ratios = existing_trip.get('ratios', {"trans": 30, "stay": 35, "food": 20}) if existing_trip else {
        "trans": 30, "stay": 35, "food": 20}
    current_img_src = existing_trip.get('image_src', PRESET_IMAGES[0]) if existing_trip else PRESET_IMAGES[0]
    default_date_str = existing_trip.get('date', TimeService.format_date(
        TimeService.get_beijing_time())) if existing_trip else TimeService.format_date(TimeService.get_beijing_time())

    origin_input = ft.TextField(label="出发地", value=default_origin, expand=True, disabled=is_locked)
    dest_input = ft.TextField(label="目的地", value=default_dest, expand=True, disabled=is_locked)
    days_drop = ft.Dropdown(label="旅行天数", options=[ft.dropdown.Option(f"{i}") for i in range(1, 16)],
                            value=str(default_days), expand=True, disabled=is_locked)
    transport_drop = ft.Dropdown(label="交通方式",
                                 options=[ft.dropdown.Option(x) for x in ["自驾", "高铁", "飞机", "巴士"]],
                                 value=default_trans, expand=True, disabled=is_locked)
    total_budget_input = ft.TextField(value=default_budget, prefix_text="¥ ", text_size=20,
                                      keyboard_type=ft.KeyboardType.NUMBER, disabled=is_locked)

    def on_date_change(e):
        date_btn.text = e.control.value.strftime('%Y-%m-%d')
        date_btn.update()

    date_picker = ft.DatePicker(on_change=on_date_change, first_date=datetime(2023, 1, 1),
                                last_date=datetime(2030, 12, 31), confirm_text="确认", cancel_text="取消",
                                help_text="选择出发日期", error_invalid_text="日期格式无效", field_hint_text="输入日期",
                                field_label_text="日期")
    page.overlay.append(date_picker)
    date_btn = ft.OutlinedButton(text=default_date_str, icon=ft.icons.CALENDAR_MONTH,
                                 on_click=lambda _: date_picker.pick_date(), disabled=is_locked, width=150)

    slider_trans = ft.Slider(min=0, max=100, divisions=20, value=default_ratios['trans'], active_color=ft.Colors.BLUE,
                             label="{value}%", disabled=is_locked)
    slider_stay = ft.Slider(min=0, max=100, divisions=20, value=default_ratios['stay'], active_color=ft.Colors.GREEN,
                            label="{value}%", disabled=is_locked)
    slider_food = ft.Slider(min=0, max=100, divisions=20, value=default_ratios['food'], active_color=ft.Colors.ORANGE,
                            label="{value}%", disabled=is_locked)

    chart = ft.PieChart(sections=[ft.PieChartSection(default_ratios['trans'], color=ft.Colors.BLUE, radius=20),
                                  ft.PieChartSection(default_ratios['stay'], color=ft.Colors.GREEN, radius=20),
                                  ft.PieChartSection(default_ratios['food'], color=ft.Colors.ORANGE, radius=20)],
                        sections_space=0, center_space_radius=40, height=120, width=120)

    ai_msg = ft.Text("行程已永久锁定，AI 建议仅供参考" if is_locked else "点击右侧按钮，让 AI 优化预算方案", size=12,
                     color=ft.Colors.GREY, italic=True)
    img_preview = ft.Image(src=current_img_src, width=400, height=150, fit=ft.ImageFit.COVER, border_radius=10)

    def pick_local_image_result(e):
        if e.files: img_preview.src = e.files[0].path; img_preview.update()

    file_picker = ft.FilePicker(on_result=pick_local_image_result);
    page.overlay.append(file_picker)

    def open_image_selector(e):
        if is_locked: return
        dlg = ft.AlertDialog(title=ft.Text("选择封面"), content=ft.Column(
            [ft.ElevatedButton("本地上传", on_click=lambda _: file_picker.pick_files()), ft.Divider(),
             ft.GridView(runs_count=3, height=200, controls=[ft.Container(image_src=s, width=80, height=80,
                                                                          on_click=lambda e, s=s: {
                                                                              setattr(img_preview, 'src', s),
                                                                              img_preview.update(),
                                                                              page.close_dialog()}) for s in
                                                             PRESET_IMAGES])], tight=True, width=400))
        page.dialog = dlg;
        dlg.open = True;
        page.update()

    def open_amap_route(e):
        e.control.text = "生成中...";
        e.control.disabled = True;
        page.update()
        try:
            map_path = AmapService.generate_route_map(origin_input.value, dest_input.value, transport_drop.value)
            webbrowser.open("file://" + map_path);
            e.control.text = "已打开"
        except:
            e.control.text = "失败"
        time.sleep(1);
        e.control.text = "查看高德实时路线";
        e.control.disabled = False;
        page.update()

    def update_chart():
        chart.sections[0].value = slider_trans.value;
        chart.sections[1].value = slider_stay.value;
        chart.sections[2].value = slider_food.value;
        chart.update()

    slider_trans.on_change = lambda e: update_chart();
    slider_stay.on_change = lambda e: update_chart();
    slider_food.on_change = lambda e: update_chart()

    def update_ui_with_plan(plan_data):
        total_budget_input.value = str(int(plan_data['total_budget']))
        slider_trans.value = plan_data['ratios']['trans']
        slider_stay.value = plan_data['ratios']['stay']
        slider_food.value = plan_data['ratios']['food']
        update_chart()
        ai_msg.value = "AI 优化完成，点击右侧图标查看详情 👉"
        page.update()

    current_ai_reason = ["暂无详细建议"]

    def show_ai_detail(e):
        page.dialog = ft.AlertDialog(title=ft.Text("AI 优化详细报告"), content=ft.Text(current_ai_reason[0]),
                                     actions=[ft.TextButton("关闭", on_click=lambda _: page.close_dialog())]);
        page.dialog.open = True;
        page.update()

    btn_view_detail = ft.IconButton(icon=ft.icons.ARTICLE, icon_color=ft.Colors.BLUE, tooltip="查看详细建议",
                                    visible=False, on_click=show_ai_detail)

    def apply_ai_suggestion(e):
        e.control.text = "AI 思考中...";
        e.control.disabled = True;
        page.update()
        current_data = {"origin": origin_input.value, "dest": dest_input.value, "days": int(days_drop.value),
                        "transport": transport_drop.value, "total_budget": int(total_budget_input.value),
                        "ratios": {"trans": slider_trans.value, "stay": slider_stay.value, "food": slider_food.value}}
        suggestion = OpenRouterService.get_trip_suggestion(current_data)
        if suggestion:
            current_ai_reason[0] = suggestion.get('reason', '无详细内容')
            update_ui_with_plan(suggestion)
            btn_view_detail.visible = True;
            btn_view_detail.update()
            page.snack_bar = ft.SnackBar(ft.Text("AI 优化方案已应用！"))
        else:
            page.snack_bar = ft.SnackBar(ft.Text("AI 连接失败"))
        page.snack_bar.open = True;
        e.control.text = "AI 智能优化建议";
        e.control.disabled = False;
        page.update()


    chat_history = existing_trip.get('chat_history', []) if existing_trip else []
    chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
    for msg in chat_history:
        if msg['role'] != 'system': chat_list.controls.append(
            chat_message_bubble(msg['content'], is_user=(msg['role'] == 'user')))

    def apply_chat_action(plan_data):
        if is_locked:
            page.snack_bar = ft.SnackBar(ft.Text("行程已锁定，无法应用 AI 修改建议"));
            page.snack_bar.open = True;
            page.update();
            return
        update_ui_with_plan(plan_data)
        chat_bottom_sheet.open = False
        page.snack_bar = ft.SnackBar(ft.Text("✅ 已应用 AI 建议的预算方案"));
        page.snack_bar.open = True;
        page.update()

    def send_chat_message(e):
        msg = chat_input.value
        if not msg: return
        chat_input.value = "";
        chat_input.update()
        chat_list.controls.append(chat_message_bubble(msg, is_user=True))

        ai_text = ft.Text("🔵 AI 正在思考...", color=ft.Colors.BLACK87)
        ai_content_col = ft.Column([ai_text], spacing=5)
        ai_container = ft.Container(content=ai_content_col, bgcolor=ft.Colors.GREY_200, padding=10,
                                    border_radius=ft.border_radius.only(top_left=10, top_right=10, bottom_right=10,
                                                                        bottom_left=0))
        chat_list.controls.append(ft.Row(controls=[ai_container], alignment=ft.MainAxisAlignment.START,
                                         vertical_alignment=ft.CrossAxisAlignment.START));
        chat_list.update()

        def process_chat():
            current_data = {"origin": origin_input.value, "dest": dest_input.value, "date": date_btn.text,
                            "days": int(days_drop.value), "transport": transport_drop.value,
                            "total_budget": total_budget_input.value,
                            "ratios": {"trans": slider_trans.value, "stay": slider_stay.value,
                                       "food": slider_food.value}, "locked": is_locked}
            response_text = OpenRouterService.chat_with_ai(current_data, msg, chat_history[-6:])


            display_text = response_text
            action_data = None
            if "@@ACTION@@" in response_text:
                parts = response_text.split("@@ACTION@@")
                if len(parts) >= 2:
                    display_text = parts[0].strip()
                    try:
                        action_data = json.loads(parts[1].strip())
                    except:
                        pass

            if not display_text and action_data: display_text = "已为您生成详细的预算方案，请点击下方按钮应用。"

            ai_text.value = ""
            for char in display_text:
                ai_text.value += char
                try:
                    ai_text.update()
                except:
                    break
                time.sleep(0.02)

            if action_data:
                btn_text = "应用 AI 建议方案" if not is_locked else "行程已锁定 (无法应用)"
                btn = ft.ElevatedButton(btn_text, icon=ft.icons.AUTO_FIX_HIGH,
                                        style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE, color=ft.Colors.WHITE),
                                        on_click=lambda e: apply_chat_action(action_data), disabled=is_locked)
                ai_content_col.controls.append(btn)
                try:
                    ai_content_col.update()
                except:
                    pass

            chat_history.append({"role": "user", "content": msg})
            chat_history.append({"role": "assistant", "content": response_text})
            if existing_trip: existing_trip['chat_history'] = chat_history; TripDataManager.upsert_trip(existing_trip)

        threading.Thread(target=process_chat, daemon=True).start()

    chat_input = ft.TextField(hint_text="问问 AI 关于这个行程...", expand=True, on_submit=send_chat_message)
    chat_bottom_sheet = ft.BottomSheet(ft.Container(padding=20, height=500, bgcolor=ft.Colors.WHITE, content=ft.Column(
        [ft.Text("AI 旅行助手", size=20, weight=ft.FontWeight.BOLD), ft.Divider(), chat_list,
         ft.Row([chat_input, ft.IconButton(ft.icons.SEND, on_click=send_chat_message)])])),
                                       on_dismiss=lambda e: print("Chat closed"))

    def open_ai_chat(e):
        page.overlay.append(chat_bottom_sheet); chat_bottom_sheet.open = True; page.update()

    def save_trip(e):
        if not origin_input.value: return
        trip_data = {
            "id": trip_id if trip_id else str(uuid.uuid4()),
            "title": f"{dest_input.value}之旅", "origin": origin_input.value, "dest": dest_input.value,
            "days": int(days_drop.value), "transport": transport_drop.value,
            "total_budget": int(total_budget_input.value),
            "ratios": {"trans": slider_trans.value, "stay": slider_stay.value, "food": slider_food.value},
            "status": "UPCOMING", "color": None, "pct": 0, "locked": is_locked, "image_src": img_preview.src,
            "date": date_btn.text, "chat_history": chat_history
        }
        TripDataManager.upsert_trip(trip_data);
        page.go("/list")

    def delete_trip(e):
        if trip_id: TripDataManager.delete_trip(trip_id); page.close_dialog(); page.go("/list")


    def confirm_delete(e):
        dlg = ft.AlertDialog(
            title=ft.Text("确认删除?"),
            content=ft.Text("删除后无法恢复。"),
            actions=[
                ft.TextButton("取消", on_click=lambda _: page.close_dialog()),
                ft.TextButton("确认删除", on_click=delete_trip, style=ft.ButtonStyle(color=ft.Colors.RED))
            ]
        )
        page.dialog = dlg
        dlg.open = True
        page.update()

    def request_lock_dialog(e):
        def confirm_lock(e):
            if existing_trip: existing_trip['locked'] = True; TripDataManager.upsert_trip(
                existing_trip); page.close_dialog(); page.go(f"/detail?id={trip_id}")

        page.dialog = ft.AlertDialog(title=ft.Text("确认锁定?"), content=ft.Text("锁定后无法修改或删除。"),
                                     actions=[ft.TextButton("取消", on_click=lambda _: page.close_dialog()),
                                              ft.TextButton("锁定", on_click=confirm_lock,
                                                            style=ft.ButtonStyle(color=ft.Colors.RED))]);
        page.dialog.open = True;
        page.update()

    actions_bar = [ft.IconButton(ft.icons.CHAT, icon_color=ft.Colors.PURPLE, tooltip="AI 聊天", on_click=open_ai_chat)]
    if existing_trip:
        lock_icon, lock_color = (ft.icons.LOCK, ft.Colors.RED) if is_locked else (ft.icons.LOCK_OPEN, ft.Colors.GREEN)
        actions_bar.append(ft.IconButton(lock_icon, icon_color=lock_color, tooltip="锁定行程",
                                         on_click=request_lock_dialog if not is_locked else None))

    return ft.View("/detail", bgcolor=ft.Colors.WHITE, controls=[
        ft.AppBar(leading=ft.IconButton(ft.icons.ARROW_BACK, on_click=lambda _: page.go("/list")),
                  title=ft.Text("行程详情"), actions=actions_bar, bgcolor=ft.Colors.WHITE, elevation=0),
        ft.Container(padding=20, expand=True, content=ft.Column(scroll=ft.ScrollMode.AUTO, controls=[
            ft.Stack([img_preview, ft.IconButton(ft.icons.EDIT, bgcolor=ft.Colors.WHITE54, top=5, right=5,
                                                 on_click=open_image_selector, visible=not is_locked)]),
            ft.Container(height=10),
            ft.Row([origin_input, ft.Icon(ft.icons.ARROW_FORWARD, color=ft.Colors.GREY), dest_input],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Container(height=10),
            ft.Row([ft.Text("出发日期:", color=ft.Colors.GREY), date_btn],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Container(height=10),
            ft.Row([days_drop, transport_drop]),
            ft.Container(height=10),
            ft.ElevatedButton(text="查看高德实时路线", icon=ft.icons.MAP,
                              style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_50, color=ft.Colors.BLUE), width=400,
                              on_click=open_amap_route),
            ft.Divider(),
            ft.Text("预算明细", color=ft.Colors.GREY),
            total_budget_input,
            ft.CupertinoSegmentedButton(selected_index=1,
                                        controls=[ft.Text("经济型"), ft.Text("舒适型"), ft.Text("豪华型")], width=300,
                                        disabled=is_locked),
            ft.Container(height=20),
            ft.Container(bgcolor=ft.Colors.GREY_50, padding=15, border_radius=10, content=ft.Row([chart, ft.Column(
                [ft.Text("结构预览", weight=ft.FontWeight.BOLD),
                 ft.ElevatedButton("AI 智能优化建议", icon=ft.icons.AUTO_AWESOME,
                                   style=ft.ButtonStyle(bgcolor=ft.Colors.PURPLE_50, color=ft.Colors.PURPLE,
                                                        shape=ft.RoundedRectangleBorder(radius=8)),
                                   on_click=apply_ai_suggestion, disabled=is_locked), btn_view_detail])],
                                                                                                 alignment=ft.MainAxisAlignment.SPACE_AROUND)),
            ft.Container(height=10),
            ft.Container(bgcolor=ft.Colors.PURPLE_50, padding=10, border_radius=5, content=ft.Row(
                [ft.Icon(ft.icons.INFO_OUTLINE, color=ft.Colors.PURPLE, size=16), ft.Container(width=10),
                 ft.Column([ai_msg], expand=True)])),
            ft.Container(height=10),
            ft.Text("明细微调", weight=ft.FontWeight.BOLD),
            ft.Row([ft.Icon(ft.icons.TRAIN, size=16), ft.Text("交通"), ft.Container(expand=True), slider_trans]),
            ft.Row([ft.Icon(ft.icons.HOTEL, size=16), ft.Text("住宿"), ft.Container(expand=True), slider_stay]),
            ft.Row([ft.Icon(ft.Icons.RESTAURANT, size=16), ft.Text("餐饮"), ft.Container(expand=True), slider_food]),
            ft.Container(height=20),
            # on_click=confirm_delete
            ft.Column([ft.FilledButton("保存行程", width=400, on_click=save_trip), ft.Container(height=10),
                       ft.OutlinedButton("删除行程", width=400, on_click=confirm_delete, style=ft.ButtonStyle(
                           color=ft.Colors.RED)) if existing_trip else ft.Container()]) if not is_locked else ft.Container(
                content=ft.Row([ft.Icon(ft.icons.LOCK), ft.Text("此行程已永久锁定")],
                               alignment=ft.MainAxisAlignment.CENTER), bgcolor=ft.Colors.RED_50, padding=15,
                border_radius=10),
            ft.Container(height=50)
        ]))
    ])