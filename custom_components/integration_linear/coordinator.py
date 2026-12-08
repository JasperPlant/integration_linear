"""DataUpdateCoordinator for integration_linear."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    IntegrationBlueprintApiClientAuthenticationError,
    IntegrationBlueprintApiClientError,
)
from .const import COMPLETED_LOOKBACK_DAYS, CONF_TEAM_STATES, CONF_TEAMS, LOGGER

if TYPE_CHECKING:
    from .api import IntegrationBlueprintApiClient
    from .data import IntegrationBlueprintConfigEntry


# https://developers.home-assistant.io/docs/integration_fetching_data#coordinated-single-api-poll-for-data-for-all-entities
class BlueprintDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching data from the API."""

    config_entry: IntegrationBlueprintConfigEntry

    async def _async_update_data(self) -> Any:
        """Update data via library."""
        try:
            client = self.config_entry.runtime_data.client
            teams = self.config_entry.data.get(CONF_TEAMS, [])
            team_states = self.config_entry.data.get(CONF_TEAM_STATES, {})

            result: dict[str, dict[str, Any]] = {}

            # Calculate cutoff date for completed issues (7 days ago)
            cutoff_date = datetime.now(UTC) - timedelta(days=COMPLETED_LOOKBACK_DAYS)
            updated_since = cutoff_date.isoformat()

            for team_id in teams:
                team_config = team_states.get(team_id, {})
                todo_states = team_config.get("todo_states", [])
                completed_state = team_config.get("completed_state")

                team_data: dict[str, Any] = {
                    "todo": [],
                    "completed": [],
                }

                # Fetch issues in todo_states (no date filter)
                if todo_states:
                    try:
                        todo_issues = await client.async_get_issues(
                            team_id=team_id,
                            state_ids=todo_states,
                        )
                        team_data["todo"] = todo_issues
                    except IntegrationBlueprintApiClientAuthenticationError:
                        # Let authentication errors reach the outer handler,
                        # which raises ConfigEntryAuthFailed and starts reauth.
                        raise
                    except IntegrationBlueprintApiClientError as exception:
                        LOGGER.warning(
                            "Failed to fetch todo issues for team %s: %s",
                            team_id,
                            exception,
                        )

                # Fetch issues in completed_state (filter: updated in last 7 days)
                if completed_state:
                    try:
                        completed_issues = await client.async_get_issues(
                            team_id=team_id,
                            state_ids=[completed_state],
                            updated_since=updated_since,
                        )
                        team_data["completed"] = completed_issues
                    except IntegrationBlueprintApiClientAuthenticationError:
                        # Let authentication errors reach the outer handler,
                        # which raises ConfigEntryAuthFailed and starts reauth.
                        raise
                    except IntegrationBlueprintApiClientError as exception:
                        LOGGER.warning(
                            "Failed to fetch completed issues for team %s: %s",
                            team_id,
                            exception,
                        )

                team_data.update(
                    await self._async_fetch_active_cycle(
                        client, team_id, todo_states, completed_state
                    )
                )

                result[team_id] = team_data
        except IntegrationBlueprintApiClientAuthenticationError as exception:
            raise ConfigEntryAuthFailed(exception) from exception
        except IntegrationBlueprintApiClientError as exception:
            raise UpdateFailed(exception) from exception
        else:
            return result

    async def _async_fetch_active_cycle(
        self,
        client: IntegrationBlueprintApiClient,
        team_id: str,
        todo_states: list[str],
        completed_state: str | None,
    ) -> dict[str, Any]:
        """
        Fetch the active cycle of a team and the issues in it.

        Returns "cycles_enabled" and "active_cycle". "active_cycle" is None if
        the team has no active cycle, otherwise a dict with the cycle and its
        "todo" and "completed" issues (same states as the team list, but
        without the 7-day limit for completed issues).
        """
        try:
            cycle_info = await client.async_get_active_cycle(team_id)
        except IntegrationBlueprintApiClientAuthenticationError:
            raise
        except IntegrationBlueprintApiClientError as exception:
            LOGGER.warning(
                "Failed to fetch the active cycle for team %s: %s",
                team_id,
                exception,
            )
            # Keep the last known cycle data, so a temporary error does not
            # empty the active cycle list. Before the first successful fetch,
            # cycles_enabled stays None (unknown).
            previous = (self.data or {}).get(team_id, {})
            return {
                "cycles_enabled": previous.get("cycles_enabled"),
                "active_cycle": previous.get("active_cycle"),
            }

        cycle = cycle_info["active_cycle"]
        if not cycle_info["cycles_enabled"] or not cycle:
            return {
                "cycles_enabled": cycle_info["cycles_enabled"],
                "active_cycle": None,
            }

        cycle_data: dict[str, Any] = {"cycle": cycle, "todo": [], "completed": []}
        for key, state_ids in (
            ("todo", todo_states),
            ("completed", [completed_state] if completed_state else []),
        ):
            if not state_ids:
                continue
            try:
                cycle_data[key] = await client.async_get_issues(
                    team_id=team_id,
                    state_ids=state_ids,
                    cycle_id=cycle["id"],
                )
            except IntegrationBlueprintApiClientAuthenticationError:
                raise
            except IntegrationBlueprintApiClientError as exception:
                LOGGER.warning(
                    "Failed to fetch %s issues in the active cycle for team %s: %s",
                    key,
                    team_id,
                    exception,
                )

        return {"cycles_enabled": True, "active_cycle": cycle_data}
