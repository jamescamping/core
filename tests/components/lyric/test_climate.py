"""Tests for the Honeywell Lyric climate platform."""

from unittest.mock import MagicMock

from aiolyric.exceptions import LyricException
import pytest

from homeassistant.components.lyric.climate import (
    ATTR_PRIORITY_TYPE,
    ATTR_SELECTED_ROOMS,
    ATTR_TIME_PERIOD,
    SERVICE_HOLD_TIME,
    SERVICE_SET_PRIORITY,
)
from homeassistant.components.lyric.const import (
    DOMAIN,
    PRIORITY_TYPE_FOLLOW_ME,
    PRIORITY_TYPE_PICK_A_ROOM,
    PRIORITY_TYPE_WHOLE_HOME,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .conftest import MAC_ID, ROOM_ID, ROOM_NAME

ENTITY_ID = "climate.my_thermostat_thermostat"


@pytest.mark.usefixtures("init_integration")
async def test_set_hold_time(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test set_hold_time calls update_thermostat with HoldUntil status."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_HOLD_TIME,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_TIME_PERIOD: "01:30:00"},
        blocking=True,
    )

    mock_lyric.update_thermostat.assert_awaited_once()
    assert (
        mock_lyric.update_thermostat.call_args.kwargs["thermostat_setpoint_status"]
        == "HoldUntil"
    )


@pytest.mark.usefixtures("init_integration")
@pytest.mark.parametrize(
    "priority_type",
    [
        pytest.param(PRIORITY_TYPE_WHOLE_HOME, id="whole_home"),
        pytest.param(PRIORITY_TYPE_FOLLOW_ME, id="follow_me"),
    ],
)
async def test_set_priority_no_rooms_modes(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
    priority_type: str,
) -> None:
    """Test WholeHome and FollowMe send an empty room list to the API."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_PRIORITY_TYPE: priority_type},
        blocking=True,
    )

    mock_lyric.update_priority.assert_awaited_once()
    _, _, called_type, room_ids = mock_lyric.update_priority.call_args.args
    assert called_type == priority_type
    assert room_ids == []


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_pick_a_room(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom resolves a room name to its integer ID."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
            ATTR_SELECTED_ROOMS: ROOM_NAME,
        },
        blocking=True,
    )

    mock_lyric.update_priority.assert_awaited_once()
    _, _, priority_type, room_ids = mock_lyric.update_priority.call_args.args
    assert priority_type == PRIORITY_TYPE_PICK_A_ROOM
    assert room_ids == [ROOM_ID]


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_pick_a_room_multiple(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom parses a comma-separated list of room names."""
    second_room = MagicMock()
    second_room.id = 1
    second_room.room_name = "Bedroom"
    mock_lyric.rooms_dict[MAC_ID][1] = second_room

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
            ATTR_SELECTED_ROOMS: f"{ROOM_NAME}, Bedroom",
        },
        blocking=True,
    )

    _, _, priority_type, room_ids = mock_lyric.update_priority.call_args.args
    assert priority_type == PRIORITY_TYPE_PICK_A_ROOM
    assert set(room_ids) == {ROOM_ID, 1}


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_pick_a_room_no_rooms_raises(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom with no rooms raises ServiceValidationError."""
    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_PRIORITY,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
            },
            blocking=True,
        )

    assert exc_info.value.translation_key == "selected_rooms_required"
    mock_lyric.update_priority.assert_not_awaited()


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_unknown_room_raises(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom with an unrecognised room name raises ServiceValidationError."""
    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_PRIORITY,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
                ATTR_SELECTED_ROOMS: "Attic",
            },
            blocking=True,
        )

    assert exc_info.value.translation_key == "unknown_room"
    assert exc_info.value.translation_placeholders == {"room_name": "Attic"}
    mock_lyric.update_priority.assert_not_awaited()


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_not_supported_raises(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test set_priority raises ServiceValidationError when device has no room sensors."""
    mock_lyric.rooms_dict.clear()

    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_PRIORITY,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_PRIORITY_TYPE: PRIORITY_TYPE_WHOLE_HOME,
            },
            blocking=True,
        )

    assert exc_info.value.translation_key == "priority_not_supported"
    mock_lyric.update_priority.assert_not_awaited()


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_api_error_raises(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test set_priority raises HomeAssistantError on API failure."""
    mock_lyric.update_priority.side_effect = LyricException("API error")

    with pytest.raises(HomeAssistantError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_PRIORITY,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_PRIORITY_TYPE: PRIORITY_TYPE_WHOLE_HOME,
            },
            blocking=True,
        )

    assert exc_info.value.translation_key == "failed_to_set_priority"
