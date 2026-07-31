import flet as ft
from views import view_splash, view_trip_list, view_trip_detail
import urllib.parse


def main(page: ft.Page):
    page.title = "AI 旅行规划助手"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0

    page.window.width = 400
    page.window.height = 850
    page.window.min_width = 380

    page.bgcolor = ft.Colors.GREY_50

    page.locale_configuration = ft.LocaleConfiguration(
        supported_locales=[ft.Locale("zh", "CN")],
        current_locale=ft.Locale("zh", "CN")
    )

    def route_change(route):
        page.views.clear()

        if page.route == "/":
            page.views.append(view_splash(page))
        elif page.route == "/list":
            page.views.append(view_trip_list(page))
        elif page.route.startswith("/detail"):
            trip_id = None
            try:
                parsed = urllib.parse.urlparse(page.route)
                params = urllib.parse.parse_qs(parsed.query)
                if 'id' in params:
                    trip_id = params['id'][0]
            except:
                pass
            page.views.append(view_trip_detail(page, trip_id))

        page.update()

    def view_pop(view):
        if len(page.views) > 1:
            page.views.pop()
            top_view = page.views[-1]
            page.go(top_view.route)
        else:
            page.go("/list")

    page.on_route_change = route_change
    page.on_view_pop = view_pop

    page.go("/")


if __name__ == "__main__":
    ft.app(target=main)