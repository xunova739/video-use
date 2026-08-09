from helpers.render import (
    LEGACY_SUB_MARGIN_V,
    resolve_subtitle_force_style,
)


def _margin_v(style: str) -> int:
    return int(style.rsplit("MarginV=", 1)[1])


def test_horizontal_safe_area_profile_uses_180px_1080p_margin() -> None:
    style = resolve_subtitle_force_style(
        {"safeAreaProfile": "generic-player-16x9-v1"}
    )

    assert _margin_v(style) == 48
    assert 48 / 288 * 1080 == 180


def test_vertical_safe_area_profile_uses_conservative_bottom_risk_margin() -> None:
    style = resolve_subtitle_force_style(
        {"safeAreaProfile": "generic-social-9x16-v1"}
    )

    assert _margin_v(style) == 67
    assert 67 / 288 >= 0.23


def test_legacy_edl_keeps_existing_conservative_margin() -> None:
    assert _margin_v(resolve_subtitle_force_style({})) == LEGACY_SUB_MARGIN_V


def test_legacy_profile_key_is_still_accepted() -> None:
    style = resolve_subtitle_force_style({"profile": "generic-player-16x9-v1"})

    assert _margin_v(style) == 48
