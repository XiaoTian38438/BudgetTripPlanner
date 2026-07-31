import flet as ft
import random


def create_donut_chart(percentage, color):
    return ft.Stack(
        controls=[
            ft.PieChart(
                sections=[
                    ft.PieChartSection(percentage, color=color, radius=5),
                    ft.PieChartSection(100 - percentage, color=ft.colors.GREY_200, radius=5),
                ],
                sections_space=0, center_space_radius=15, height=40, width=40,
            ),
            ft.Container(content=ft.Text(f"{int(percentage)}%", size=8, weight=ft.FontWeight.BOLD),
                         alignment=ft.alignment.center, width=40, height=40)
        ], width=40, height=40
    )


def trip_card(trip_data, on_click_action=None):
    title = trip_data['title']
    date = trip_data.get('date', '待定')
    budget = f"¥{trip_data['total_budget']}"
    spent = f"¥{int(trip_data['total_budget'] * (trip_data.get('pct', 0) / 100))}"
    status = trip_data.get('status', 'UPCOMING')

    status_color = {"UPCOMING": ft.Colors.BLUE, "ACTIVE": ft.Colors.GREEN, "COMPLETED": ft.Colors.GREY}.get(status,
                                                                                                            ft.Colors.BLUE)

    img_src = trip_data.get('image_src', "https://picsum.photos/400/200")
    percent = trip_data.get('pct', 0)
    is_locked = trip_data.get('locked', False)

    return ft.Card(
        elevation=5, color=ft.Colors.WHITE,
        content=ft.Container(
            border_radius=15, padding=0, on_click=on_click_action,
            content=ft.Column([
                ft.Container(
                    height=120, bgcolor=ft.Colors.BLUE_GREY_100,
                    border_radius=ft.border_radius.only(top_left=15, top_right=15),
                    content=ft.Stack([
                        ft.Image(src=img_src, fit=ft.ImageFit.COVER, opacity=0.8, width=400, height=120,
                                 error_content=ft.Icon(ft.icons.BROKEN_IMAGE)),
                        ft.Container(content=ft.Text(status, color=ft.Colors.WHITE, size=10, weight=ft.FontWeight.BOLD),
                                     bgcolor=status_color, padding=ft.padding.symmetric(horizontal=8, vertical=4),
                                     border_radius=5, left=10, bottom=10),
                        ft.Container(content=ft.Icon(ft.icons.LOCK, color=ft.Colors.WHITE, size=16),
                                     bgcolor=ft.Colors.BLACK45, padding=5, border_radius=50, right=10, top=10,
                                     visible=is_locked)
                    ])
                ),
                ft.Container(padding=15, content=ft.Row([ft.Column([ft.Text(title, size=18, weight=ft.FontWeight.BOLD),
                                                                    ft.Row([ft.Icon(ft.icons.CALENDAR_MONTH, size=14,
                                                                                    color=ft.Colors.GREY),
                                                                            ft.Text(date, size=12,
                                                                                    color=ft.Colors.GREY)]),
                                                                    ft.Container(height=5),
                                                                    ft.Text(f"预算: {budget}", size=12,
                                                                            color=ft.Colors.BLUE),
                                                                    ft.Text(f"已用: {spent}", size=12,
                                                                            color=ft.Colors.GREY)]),
                                                         create_donut_chart(percent,
                                                                            ft.Colors.BLUE if percent < 80 else ft.Colors.ORANGE)],
                                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
            ])
        )
    )


def chat_message_bubble(message, is_user=False):
    return ft.Row(
        controls=[
            ft.Container(
                content=ft.Text(message, color=ft.Colors.WHITE if is_user else ft.Colors.BLACK87),
                bgcolor=ft.Colors.BLUE if is_user else ft.Colors.GREY_200,
                padding=10,
                border_radius=ft.border_radius.only(
                    top_left=10, top_right=10,
                    bottom_left=0 if is_user else 10,
                    bottom_right=10 if is_user else 0
                ),
            )
        ],
        alignment=ft.MainAxisAlignment.END if is_user else ft.MainAxisAlignment.START,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )