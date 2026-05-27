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
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from .conftest import MAC_ID, ROOM_ID

ENTITY_ID = "climate.my_thermostat_thermostat"
ROOM_SENSOR_UNIQUE_ID = f"{MAC_ID}_room{ROOM_ID}_acc0_room_temperature"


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
async def test_set_priority_follow_me(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test FollowMe sends only priorityType (no selectedRooms) to the API."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_PRIORITY_TYPE: PRIORITY_TYPE_FOLLOW_ME},
        blocking=True,
    )

    mock_lyric._client.request.assert_awaited_once()
    method, _ = mock_lyric._client.request.call_args.args
    body = mock_lyric._client.request.call_args.kwargs["json"]
    assert method == "PUT"
    assert body == {"currentPriority": {"priorityType": PRIORITY_TYPE_FOLLOW_ME}}


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_whole_home_sends_all_rooms(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test WholeHome is translated to PickARoom with all known room IDs."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_PRIORITY_TYPE: PRIORITY_TYPE_WHOLE_HOME},
        blocking=True,
    )

    mock_lyric._client.request.assert_awaited_once()
    method, _ = mock_lyric._client.request.call_args.args
    body = mock_lyric._client.request.call_args.kwargs["json"]
    assert method == "PUT"
    assert body == {
        "currentPriority": {
            "priorityType": PRIORITY_TYPE_PICK_A_ROOM,
            "selectedRooms": [ROOM_ID],
        }
    }


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_pick_a_room(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom resolves a room sensor entity to its integer room ID."""
    registry = er.async_get(hass)
    entry = registry.async_get_or_create(
        Platform.SENSOR, DOMAIN, ROOM_SENSOR_UNIQUE_ID
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
            ATTR_SELECTED_ROOMS: [entry.entity_id],
        },
        blocking=True,
    )

    mock_lyric._client.request.assert_awaited_once()
    body = mock_lyric._client.request.call_args.kwargs["json"]
    assert body == {
        "currentPriority": {
            "priorityType": PRIORITY_TYPE_PICK_A_ROOM,
            "selectedRooms": [ROOM_ID],
        }
    }


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_pick_a_room_thermostat_sensor(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom maps the thermostat indoor_temperature entity to its room ID."""
    mock_accessory = MagicMock()
    mock_accessory.type = "Thermostat"
    mock_lyric.rooms_dict[MAC_ID][ROOM_ID].accessories = [mock_accessory]

    registry = er.async_get(hass)
    entry = registry.async_get_or_create(
        Platform.SENSOR, DOMAIN, f"{MAC_ID}_indoor_temperature"
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
            ATTR_SELECTED_ROOMS: [entry.entity_id],
        },
        blocking=True,
    )

    mock_lyric._client.request.assert_awaited_once()
    body = mock_lyric._client.request.call_args.kwargs["json"]
    assert body == {
        "currentPriority": {
            "priorityType": PRIORITY_TYPE_PICK_A_ROOM,
            "selectedRooms": [ROOM_ID],
        }
    }


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_pick_a_room_multiple(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom resolves multiple room sensor entities to integer room IDs."""
    second_room = MagicMock()
    second_room.id = 1
    second_room.room_name = "Bedroom"
    mock_lyric.rooms_dict[MAC_ID][1] = second_room

    registry = er.async_get(hass)
    entry_0 = registry.async_get_or_create(
        Platform.SENSOR, DOMAIN, ROOM_SENSOR_UNIQUE_ID
    )
    entry_1 = registry.async_get_or_create(
        Platform.SENSOR, DOMAIN, f"{MAC_ID}_room1_acc0_room_temperature"
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
            ATTR_SELECTED_ROOMS: [entry_0.entity_id, entry_1.entity_id],
        },
        blocking=True,
    )

    body = mock_lyric._client.request.call_args.kwargs["json"]
    assert body["currentPriority"]["priorityType"] == PRIORITY_TYPE_PICK_A_ROOM
    assert set(body["currentPriority"]["selectedRooms"]) == {ROOM_ID, 1}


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
    mock_lyric._client.request.assert_not_awaited()


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_entity_not_room_sensor_raises(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test PickARoom with an entity whose unique_id lacks a room ID raises ServiceValidationError."""
    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_PRIORITY,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_PRIORITY_TYPE: PRIORITY_TYPE_PICK_A_ROOM,
                ATTR_SELECTED_ROOMS: [ENTITY_ID],
            },
            blocking=True,
        )

    assert exc_info.value.translation_key == "entity_not_room_sensor"
    assert exc_info.value.translation_placeholders == {"entity_id": ENTITY_ID}
    mock_lyric._client.request.assert_not_awaited()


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
    mock_lyric._client.request.assert_not_awaited()


@pytest.mark.usefixtures("init_integration")
async def test_set_priority_api_error_raises(
    hass: HomeAssistant,
    mock_lyric: MagicMock,
) -> None:
    """Test set_priority raises HomeAssistantError on API failure."""
    mock_lyric._client.request.side_effect = LyricException("API error")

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
