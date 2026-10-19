"""Bernard's look: tokens and the few components every page builds with.

The idea: the app is the robot. Its LED eyes (eyes.py) are the face and the
status light; surfaces are the warm paper of a desk object; amber is the
robot's top light, kept for the one primary action and what is live. Rules
in UI_DESIGN.md. Pages take colors from the theme roles (ft.Colors.PRIMARY,
SURFACE_CONTAINER...), never hex values: light and dark come for free.
"""
import flet as ft

# Type: Fraunces (soft, a little wonky) for titles, Figtree for the interface,
# JetBrains Mono for times, counts and logs (no tabular figures in Flet text).
# One file per weight: Flutter does not apply weights to variable fonts.
FONTS = {
    "Figtree": "fonts/Figtree-Regular.ttf",
    "Figtree Medium": "fonts/Figtree-Medium.ttf",
    "Figtree SemiBold": "fonts/Figtree-SemiBold.ttf",
    "Figtree Bold": "fonts/Figtree-Bold.ttf",
    "Fraunces": "fonts/Fraunces-SoftSemiBold.ttf",
    "Mono": "fonts/JetBrainsMono-Regular.ttf",
    "Mono Medium": "fonts/JetBrainsMono-Medium.ttf",
}
BODY, MEDIUM, SEMIBOLD, BOLD = "Figtree", "Figtree Medium", "Figtree SemiBold", "Figtree Bold"
DISPLAY, MONO, MONO_MEDIUM = "Fraunces", "Mono", "Mono Medium"

# Spacing (4 px base) and radii by purpose
S1, S2, S3, S4, S6, S8, S12 = 4, 8, 12, 16, 24, 32, 48
R_CHIP, R_ROW, R_CARD, R_FACE = 8, 12, 18, 22

# Motion: short, eased; exits faster than entrances
FAST = ft.Animation(140, ft.AnimationCurve.EASE_OUT)
MEDIUM_MOTION = ft.Animation(220, ft.AnimationCurve.EASE_OUT_CUBIC)

# The robot's face: always dark, like the real diffuser over the LED matrix
FACE = "#171412"
LED_ON = "#FFF3DC"   # the warm white LEDs
LED_OFF = "#2C2620"  # unlit LEDs stay faintly visible, as on the robot

LIGHT = ft.ColorScheme(
    primary="#D06A22", on_primary="#2A1709",  # the top light (3.4:1 on cards, ink 4.7:1 on it)
    primary_container="#F6DAC0", on_primary_container="#4A2A0E",
    secondary="#9C4A12", on_secondary="#FFFFFF",  # amber as text: links, live labels
    secondary_container="#EFE3D0", on_secondary_container="#3D2A18",
    tertiary="#4C7565", on_tertiary="#FFFFFF",  # the bonus board, in logs
    tertiary_container="#D5E6DD", on_tertiary_container="#173328",
    error="#B0372A", on_error="#FFFFFF", error_container="#F8DAD3", on_error_container="#4A120B",
    surface="#F4EEE3", on_surface="#2B241E", on_surface_variant="#6A5D50",
    surface_container_lowest="#FFFFFF", surface_container_low="#ECE4D5",
    surface_container="#FBF8F2", surface_container_high="#E5DBCA", surface_container_highest="#DCD0BD",
    outline="#9C8D7E", outline_variant="#DDD2C1",
    inverse_surface="#332B24", on_inverse_surface="#F4EEE3", inverse_primary="#F0994E",
    shadow="#3B2A18", scrim="#000000", surface_tint="#00000000",
)

DARK = ft.ColorScheme(
    primary="#F0994E", on_primary="#2A1709",
    primary_container="#5A3517", on_primary_container="#FFDDBF",
    secondary="#F4B07A", on_secondary="#2A1709",
    secondary_container="#3A2E23", on_secondary_container="#F1E2CF",
    tertiary="#8DB6A6", on_tertiary="#10261D",
    tertiary_container="#24443A", on_tertiary_container="#CDE7DB",
    error="#F09A8A", on_error="#3B0E06", error_container="#5C1D13", on_error_container="#FFDAD2",
    surface="#1B1814", on_surface="#F1E9DC", on_surface_variant="#B8AA9A",
    surface_container_lowest="#110F0C", surface_container_low="#15120F",
    surface_container="#25201B", surface_container_high="#302922", surface_container_highest="#3A322A",
    outline="#7A6D60", outline_variant="#3A322A",
    inverse_surface="#F1E9DC", on_inverse_surface="#2B241E", inverse_primary="#D06A22",
    shadow="#000000", scrim="#000000", surface_tint="#00000000",
)


def theme(scheme):
    return ft.Theme(
        color_scheme=scheme,
        font_family=BODY,
        use_material3=True,
        scaffold_bgcolor=scheme.surface,
        divider_color=scheme.outline_variant,
        tooltip_theme=ft.TooltipTheme(text_style=ft.TextStyle(font_family=BODY, size=13)),
        slider_theme=ft.SliderTheme(active_track_color=scheme.primary, thumb_color=scheme.primary,
                                    inactive_track_color=scheme.surface_container_highest),
        progress_indicator_theme=ft.ProgressIndicatorTheme(color=scheme.primary,
                                                           linear_track_color=scheme.surface_container_highest),
    )


def setup(page):
    page.fonts = FONTS
    page.theme = theme(LIGHT)
    page.dark_theme = theme(DARK)
    page.theme_mode = ft.ThemeMode.SYSTEM


# ---- text

def title(text):
    return ft.Text(text, font_family=DISPLAY, size=32, color=ft.Colors.ON_SURFACE)


def display(text, **kwargs):
    """The one big line of a page: what plays, how many tracks..."""
    return ft.Text(text, font_family=DISPLAY, size=40, color=ft.Colors.ON_SURFACE, **kwargs)


def heading(text, **kwargs):
    return ft.Text(text, font_family=SEMIBOLD, size=17, color=ft.Colors.ON_SURFACE, **kwargs)


def body(text="", **kwargs):
    kwargs.setdefault("color", ft.Colors.ON_SURFACE)
    return ft.Text(text, font_family=BODY, size=15, **kwargs)


def muted(text="", size=14, **kwargs):
    return ft.Text(text, font_family=BODY, size=size, color=ft.Colors.ON_SURFACE_VARIANT, **kwargs)


def mono(text="", size=13, **kwargs):
    kwargs.setdefault("color", ft.Colors.ON_SURFACE_VARIANT)
    return ft.Text(text, font_family=MONO, size=size, **kwargs)


# ---- surfaces

def card(content, padding=S6, **kwargs):
    """A raised sheet of paper: lighter than the page, no border, a soft shadow."""
    return ft.Container(
        content, padding=padding, border_radius=R_CARD, bgcolor=ft.Colors.SURFACE_CONTAINER,
        shadow=ft.BoxShadow(blur_radius=18, spread_radius=-6, offset=ft.Offset(0, 6),
                            color=ft.Colors.with_opacity(0.10, ft.Colors.SHADOW)),
        **kwargs)


def well(content, padding=S4, **kwargs):
    """A recessed area: the console, empty states."""
    return ft.Container(content, padding=padding, border_radius=R_CARD,
                        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, **kwargs)


def page_header(heading_text, subtitle):
    return ft.Column([title(heading_text), muted(subtitle, size=15)], spacing=S1)


# ---- buttons: one primary per page (pill, amber), the rest quieter

def _label(text, icon):
    parts = [ft.Icon(icon, size=20)] if icon else []
    parts.append(ft.Text(text, font_family=SEMIBOLD, size=15))
    return ft.Row(parts, spacing=S2, tight=True, alignment=ft.MainAxisAlignment.CENTER)


def primary_button(text, icon=None, on_click=None, **kwargs):
    return ft.FilledButton(
        content=_label(text, icon), on_click=on_click,
        style=ft.ButtonStyle(shape=ft.StadiumBorder(), padding=ft.Padding.symmetric(horizontal=22, vertical=16),
                             bgcolor={ft.ControlState.DEFAULT: ft.Colors.PRIMARY,
                                      ft.ControlState.DISABLED: ft.Colors.SURFACE_CONTAINER_HIGH},
                             color={ft.ControlState.DEFAULT: ft.Colors.ON_PRIMARY,
                                    ft.ControlState.DISABLED: ft.Colors.ON_SURFACE_VARIANT},
                             elevation=0),
        **kwargs)


def secondary_button(text, icon=None, on_click=None, **kwargs):
    return ft.OutlinedButton(
        content=_label(text, icon), on_click=on_click,
        style=ft.ButtonStyle(shape=ft.StadiumBorder(), padding=ft.Padding.symmetric(horizontal=18, vertical=14),
                             color=ft.Colors.ON_SURFACE,
                             side=ft.BorderSide(1, ft.Colors.OUTLINE)),
        **kwargs)


def quiet_button(text, icon=None, on_click=None, **kwargs):
    return ft.TextButton(
        content=_label(text, icon), on_click=on_click,
        style=ft.ButtonStyle(shape=ft.StadiumBorder(), padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                             color=ft.Colors.ON_SURFACE_VARIANT),
        **kwargs)


def set_label(button, text, icon=None):
    """Change a theme button's text (and icon) after it was built."""
    button.content = _label(text, icon)


# ---- small things

def chip(text, selected=True, on_select=None, tooltip=None):
    """A filter chip: the check shows its state, so color is not the only sign."""
    return ft.Chip(
        label=ft.Text(text, font_family=MEDIUM, size=13), selected=selected, on_select=on_select,
        show_checkmark=True, tooltip=tooltip,
        bgcolor=ft.Colors.SURFACE_CONTAINER, selected_color=ft.Colors.SECONDARY_CONTAINER,
        check_color=ft.Colors.ON_SECONDARY_CONTAINER,
        border_side=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
        shape=ft.RoundedRectangleBorder(radius=R_CHIP))


def tag(text, color=ft.Colors.ON_SECONDARY_CONTAINER, bgcolor=ft.Colors.SECONDARY_CONTAINER):
    return ft.Container(ft.Text(text, font_family=SEMIBOLD, size=12, color=color),
                        bgcolor=bgcolor, border_radius=6, padding=ft.Padding.symmetric(horizontal=8, vertical=2))


def clock(seconds):
    """m:ss (h:mm:ss past an hour), for the progress and the track lengths."""
    seconds = max(0, int(seconds or 0))
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"
