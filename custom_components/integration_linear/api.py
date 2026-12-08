"""Linear API Client."""

from __future__ import annotations

import asyncio
import socket
from typing import TYPE_CHECKING, Any

import aiohttp
import async_timeout
from homeassistant.helpers.typing import UNDEFINED, UndefinedType

from .const import LOGGER

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

LINEAR_GRAPHQL_ENDPOINT = "https://api.linear.app/graphql"
HTTP_STATUS_BAD_REQUEST = 400
HTTP_STATUS_UNAUTHORIZED = 401
HTTP_STATUS_FORBIDDEN = 403
# Issues per request when paginating (Linear allows 1-250, default 50)
ISSUES_PAGE_SIZE = 100
# Nodes per request for other paginated lists (teams, states, labels)
PAGE_SIZE = 100


class IntegrationBlueprintApiClientError(Exception):
    """Exception to indicate a general API error."""


class IntegrationBlueprintApiClientCommunicationError(
    IntegrationBlueprintApiClientError,
):
    """Exception to indicate a communication error."""


class IntegrationBlueprintApiClientAuthenticationError(
    IntegrationBlueprintApiClientError,
):
    """Exception to indicate an authentication error."""


def _verify_response_or_raise(response: aiohttp.ClientResponse) -> None:
    """Verify that the response is valid."""
    if response.status in (HTTP_STATUS_UNAUTHORIZED, HTTP_STATUS_FORBIDDEN):
        msg = "Invalid API token"
        raise IntegrationBlueprintApiClientAuthenticationError(
            msg,
        )
    response.raise_for_status()


def _raise_authentication_error() -> None:
    """Raise authentication error."""
    msg = "Invalid API token"
    raise IntegrationBlueprintApiClientAuthenticationError(msg)


def _raise_graphql_error(error_messages: list[str]) -> None:
    """Raise GraphQL error."""
    error_msg = f"GraphQL errors: {', '.join(error_messages)}"
    raise IntegrationBlueprintApiClientError(error_msg)


def _is_auth_error(response: aiohttp.ClientResponse, result: Any) -> bool:
    """Return True if the response is an authentication error."""
    if response.status in (HTTP_STATUS_UNAUTHORIZED, HTTP_STATUS_FORBIDDEN):
        return True
    if response.status >= HTTP_STATUS_BAD_REQUEST and "errors" in result:
        for err in result["errors"]:
            message = err.get("message", "Unknown error")
            status_code = err.get("extensions", {}).get("statusCode")
            if status_code in (401, 403) or "unauthorized" in message.lower():
                return True
    return False


def _log_graphql_errors(errors: list[dict[str, Any]]) -> list[str]:
    """Log GraphQL errors and return their messages."""
    error_messages = []
    for err in errors:
        error_messages.append(err.get("message", "Unknown error"))

        # Extract user-presentable message if available
        user_msg = err.get("extensions", {}).get("userPresentableMessage")
        if user_msg:
            LOGGER.error("GraphQL error user message: %s", user_msg)

        # Log full error details for debugging
        LOGGER.debug("GraphQL error details: %s", repr(err))
    return error_messages


def _raise_for_errors(response: aiohttp.ClientResponse, result: Any) -> None:
    """Raise the matching exception if the response contains an error."""
    # Check for HTTP errors
    if response.status in (HTTP_STATUS_UNAUTHORIZED, HTTP_STATUS_FORBIDDEN):
        _raise_authentication_error()

    if response.status >= HTTP_STATUS_BAD_REQUEST:
        # Check for GraphQL errors in response
        if "errors" in result:
            error_messages = _log_graphql_errors(result["errors"])
            if any("unauthorized" in msg.lower() for msg in error_messages):
                _raise_authentication_error()
            _raise_graphql_error(error_messages)
        response.raise_for_status()

    # Check for GraphQL errors in successful response
    if "errors" in result:
        error_messages = _log_graphql_errors(result["errors"])
        if any(
            "401" in msg or "403" in msg or "unauthorized" in msg.lower()
            for msg in error_messages
        ):
            _raise_authentication_error()
        _raise_graphql_error(error_messages)


class IntegrationBlueprintApiClient:
    """Linear API Client."""

    def __init__(
        self,
        api_token: str,
        session: aiohttp.ClientSession,
        token_refresh_callback: Callable[[], Awaitable[str]] | None = None,
        *,
        is_oauth_token: bool = False,
    ) -> None:
        """
        Initialize Linear API Client.

        Args:
            api_token: A personal API key or an OAuth2 access token
            session: The aiohttp client session to use
            token_refresh_callback: Called to obtain a new OAuth2 access token
                after an authentication error
            is_oauth_token: True if api_token is an OAuth2 access token.
                Linear expects personal API keys as-is in the Authorization
                header and OAuth2 access tokens prefixed with "Bearer".

        """
        self._api_token = api_token
        self._session = session
        self._token_refresh_callback = token_refresh_callback
        self._is_oauth_token = is_oauth_token
        self._refresh_lock = asyncio.Lock()

    def _authorization_header(self, token: str) -> str:
        """Return the Authorization header value for the given token."""
        if self._is_oauth_token:
            return f"Bearer {token}"
        return token

    async def _async_get_all_nodes(
        self,
        query: str,
        path: tuple[str, ...],
        variables: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Return the nodes of all pages of a paginated connection.

        Linear returns at most `first` nodes per request (50 by default). The
        query must take $first and $after, and select pageInfo { hasNextPage
        endCursor } and nodes on the connection at `path` below "data".
        """
        variables = {**(variables or {}), "first": PAGE_SIZE}
        nodes: list[dict[str, Any]] = []
        while True:
            result = await self._graphql_query(query, variables)
            connection: dict[str, Any] = result.get("data") or {}
            for key in path:
                connection = connection.get(key) or {}
            nodes.extend(connection.get("nodes", []))
            page_info = connection.get("pageInfo") or {}
            end_cursor = page_info.get("endCursor")
            if not page_info.get("hasNextPage") or not end_cursor:
                return nodes
            variables["after"] = end_cursor

    async def async_validate_token(self) -> None:
        """Validate the API token by making a simple query."""
        query = "query { viewer { id } }"
        await self._graphql_query(query)

    async def async_get_teams(self) -> list[dict[str, Any]]:
        """Get all teams for the authenticated user."""
        query = """
        query GetTeams($first: Int!, $after: String) {
            teams(first: $first, after: $after) {
                pageInfo {
                    hasNextPage
                    endCursor
                }
                nodes {
                    id
                    name
                    key
                }
            }
        }
        """
        return await self._async_get_all_nodes(query, ("teams",))

    async def async_get_team_by_identifier(
        self, identifier: str
    ) -> dict[str, Any] | None:
        """Get a team by its identifier (key/prefix)."""
        teams = await self.async_get_teams()
        for team in teams:
            if team.get("key") == identifier.upper():
                return team
        return None

    async def async_get_workflow_states(self, team_id: str) -> list[dict[str, Any]]:
        """Get workflow states for a specific team."""
        query = """
        query GetTeamStates($teamId: String!, $first: Int!, $after: String) {
            team(id: $teamId) {
                states(first: $first, after: $after) {
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                    nodes {
                        id
                        name
                        type
                    }
                }
            }
        }
        """
        return await self._async_get_all_nodes(
            query, ("team", "states"), {"teamId": team_id}
        )

    async def async_get_user_by_email(self, email: str) -> dict[str, Any] | None:
        """Get a user by email address."""
        query = """
        query GetUserByEmail($email: String!) {
            users(filter: { email: { eq: $email } }) {
                nodes {
                    id
                    name
                    email
                }
            }
        }
        """
        variables = {"email": email}
        result = await self._graphql_query(query, variables)
        users = result.get("data", {}).get("users", {}).get("nodes", [])
        return users[0] if users else None

    async def async_get_labels(self, team_id: str) -> list[dict[str, Any]]:
        """Get all labels for a specific team."""
        query = """
        query GetTeamLabels($teamId: String!, $first: Int!, $after: String) {
            team(id: $teamId) {
                labels(first: $first, after: $after) {
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                    nodes {
                        id
                        name
                    }
                }
            }
        }
        """
        return await self._async_get_all_nodes(
            query, ("team", "labels"), {"teamId": team_id}
        )

    async def async_get_label_by_name(
        self, team_id: str, label_name: str
    ) -> dict[str, Any] | None:
        """Get a label by name for a specific team."""
        labels = await self.async_get_labels(team_id)
        for label in labels:
            if label.get("name") == label_name:
                return label
        return None

    async def async_get_state_by_name_or_id(
        self, team_id: str, state_name_or_id: str
    ) -> dict[str, Any] | None:
        """Get a workflow state by name or ID for a specific team."""
        states = await self.async_get_workflow_states(team_id)
        for state in states:
            state_id = state.get("id")
            state_name = state.get("name")
            if state_name_or_id in (state_id, state_name):
                return state
        return None

    async def async_get_data(self) -> Any:
        """Get data from the API."""
        # Placeholder for future implementation
        return {}

    async def async_get_issues(
        self,
        team_id: str,
        state_ids: list[str],
        updated_since: str | None = None,
        cycle_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Get issues for a team filtered by state IDs.

        Args:
            team_id: The team ID
            state_ids: Only return issues in one of these workflow states
            updated_since: Only return issues updated on or after this time
            cycle_id: Only return issues in this cycle

        """
        issue_filter: dict[str, Any] = {
            "team": {"id": {"eq": team_id}},
            "state": {"id": {"in": state_ids}},
        }
        if updated_since:
            issue_filter["updatedAt"] = {"gte": updated_since}
        if cycle_id:
            issue_filter["cycle"] = {"id": {"eq": cycle_id}}

        query = """
        query GetIssues($filter: IssueFilter!, $first: Int!, $after: String) {
            issues(filter: $filter, first: $first, after: $after) {
                pageInfo {
                    hasNextPage
                    endCursor
                }
                nodes {
                    id
                    title
                    description
                    dueDate
                    state {
                        id
                        name
                    }
                    updatedAt
                    url
                }
            }
        }
        """
        variables: dict[str, Any] = {"filter": issue_filter}

        # Linear returns at most `first` issues per request (50 by default),
        # so follow the cursor until all pages have been fetched.
        variables["first"] = ISSUES_PAGE_SIZE
        issues: list[dict[str, Any]] = []
        while True:
            result = await self._graphql_query(query, variables)
            connection = result.get("data", {}).get("issues", {})
            issues.extend(connection.get("nodes", []))
            page_info = connection.get("pageInfo", {})
            end_cursor = page_info.get("endCursor")
            if not page_info.get("hasNextPage") or not end_cursor:
                return issues
            variables["after"] = end_cursor

    async def async_get_active_cycle(self, team_id: str) -> dict[str, Any]:
        """
        Get whether a team uses cycles, and its active cycle.

        Returns a dict with "cycles_enabled" (bool) and "active_cycle" (the
        cycle containing the current time, or None if there is none).
        """
        query = """
        query GetActiveCycle($teamId: String!) {
            team(id: $teamId) {
                cyclesEnabled
                activeCycle {
                    id
                    number
                    name
                    startsAt
                    endsAt
                }
            }
        }
        """
        variables = {"teamId": team_id}
        result = await self._graphql_query(query, variables)
        team = result.get("data", {}).get("team") or {}
        return {
            "cycles_enabled": bool(team.get("cyclesEnabled")),
            "active_cycle": team.get("activeCycle"),
        }

    async def async_update_issue(
        self,
        issue_id: str,
        state_id: str | None = None,
        description: str | None | UndefinedType = UNDEFINED,
        due_date: str | None | UndefinedType = UNDEFINED,
        title: str | None = None,
    ) -> dict[str, Any]:
        """
        Update an issue's title, state, description and/or due date.

        Only the fields that are passed are sent to Linear.

        Args:
            issue_id: The ID of the issue to update
            state_id: The new state ID, or None to not update the state
            description: The new description. None or an empty string clears
                it; leave it out to not update the description.
            due_date: The new due date (YYYY-MM-DD). None clears it; leave it
                out to not update the due date.
            title: The new title, or None to not update the title. Linear does
                not accept an empty title.

        """
        # Build input object string and variable declarations with only provided fields
        input_parts: list[str] = []
        variable_declarations: list[str] = ["$issueId: String!"]
        variables: dict[str, Any] = {
            "issueId": issue_id,
        }

        if title:
            input_parts.append("title: $title")
            variable_declarations.append("$title: String")
            variables["title"] = title

        if state_id is not None:
            input_parts.append("stateId: $stateId")
            variable_declarations.append("$stateId: String")
            variables["stateId"] = state_id

        # Linear clears the description when it receives an empty string
        if description is not UNDEFINED:
            input_parts.append("description: $description")
            variable_declarations.append("$description: String")
            variables["description"] = description or ""

        # Linear expects TimelessDate, not DateTime; null clears the due date
        if due_date is not UNDEFINED:
            input_parts.append("dueDate: $dueDate")
            variable_declarations.append("$dueDate: TimelessDate")
            variables["dueDate"] = due_date

        if not input_parts:
            msg = (
                "At least one of title, state_id, description, or due_date "
                "must be provided"
            )
            raise ValueError(msg)

        input_str = ",\n                    ".join(input_parts)
        variable_decls_str = ",\n            ".join(variable_declarations)

        mutation = f"""
        mutation UpdateIssue(
            {variable_decls_str}
        ) {{
            issueUpdate(
                id: $issueId,
                input: {{
                    {input_str}
                }}
            ) {{
                success
                issue {{
                    id
                    title
                    description
                    dueDate
                    state {{
                        id
                        name
                    }}
                    updatedAt
                }}
            }}
        }}
        """

        result = await self._graphql_query(mutation, variables)
        issue_update = result.get("data", {}).get("issueUpdate", {})
        if not issue_update.get("success"):
            msg = "Failed to update issue"
            raise IntegrationBlueprintApiClientError(msg)
        return issue_update.get("issue", {})

    async def async_create_issue(
        self,
        title: str,
        team_id: str,
        state_id: str,
        description: str | None = None,
        due_date: str | None = None,
        created_by_user: str | None = None,
        created_by_user_avatar_url: str | None = None,
        cycle_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Create a new issue.

        Args:
            title: The issue title
            team_id: The team ID
            state_id: The workflow state ID
            description: Optional description
            due_date: Optional due date (ISO 8601 format)
            created_by_user: Name/identifier of the user creating the issue
            created_by_user_avatar_url: URL of the user's avatar
            cycle_id: Optional cycle to add the issue to

        """
        # Build variable declarations and input fields dynamically
        variable_declarations: list[str] = [
            "$title: String!",
            "$teamId: String!",
            "$stateId: String",
        ]
        input_fields: list[str] = [
            "title: $title",
            "teamId: $teamId",
            "stateId: $stateId",
        ]
        variables: dict[str, Any] = {
            "title": title,
            "teamId": team_id,
            "stateId": state_id,
        }

        # Add createAsUser if provided
        if created_by_user:
            variable_declarations.append("$createAsUser: String")
            input_fields.append("createAsUser: $createAsUser")
            variables["createAsUser"] = created_by_user

        if created_by_user_avatar_url:
            variable_declarations.append("$displayIconUrl: String")
            input_fields.append("displayIconUrl: $displayIconUrl")
            variables["displayIconUrl"] = created_by_user_avatar_url

        if description:
            variable_declarations.append("$description: String")
            input_fields.append("description: $description")
            variables["description"] = description

        if due_date:
            # Linear expects TimelessDate, not DateTime
            variable_declarations.append("$dueDate: TimelessDate")
            input_fields.append("dueDate: $dueDate")
            variables["dueDate"] = due_date

        if cycle_id:
            variable_declarations.append("$cycleId: String")
            input_fields.append("cycleId: $cycleId")
            variables["cycleId"] = cycle_id

        variable_decls_str = ",\n            ".join(variable_declarations)
        input_fields_str = ",\n                    ".join(input_fields)

        mutation = f"""
        mutation CreateIssue(
            {variable_decls_str}
        ) {{
            issueCreate(
                input: {{
                    {input_fields_str}
                }}
            ) {{
                success
                issue {{
                    id
                    title
                    description
                    dueDate
                    state {{
                        id
                        name
                    }}
                    updatedAt
                    url
                }}
            }}
        }}
        """

        result = await self._graphql_query(mutation, variables)
        issue_create = result.get("data", {}).get("issueCreate", {})
        if not issue_create.get("success"):
            msg = "Failed to create issue"
            raise IntegrationBlueprintApiClientError(msg)
        return issue_create.get("issue", {})

    async def async_create_issue_advanced(
        self,
        title: str,
        team_id: str,
        assignee_email: str | None = None,
        label_names: list[str] | None = None,
        state_name_or_id: str | None = None,
        description: str | None = None,
        due_date: str | None = None,
        created_by_user: str | None = None,
    ) -> dict[str, Any]:
        """
        Create a new issue with advanced features.

        Args:
            title: The issue title
            team_id: The team ID
            assignee_email: Email address of the user to assign (must exist)
            label_names: List of label names to add (must exist)
            state_name_or_id: State name or ID to set
            description: Optional description
            due_date: Optional due date (ISO 8601 format)
            created_by_user: Name/identifier of the user creating the issue

        Raises:
            IntegrationBlueprintApiClientError: If user doesn't exist,
                labels don't exist, or state doesn't exist.

        """
        assignee_id, label_ids, state_id = await self._async_resolve_references(
            team_id, assignee_email, label_names, state_name_or_id
        )

        # Build variable declarations and input fields dynamically
        variable_declarations: list[str] = [
            "$title: String!",
            "$teamId: String!",
        ]
        input_fields: list[str] = [
            "title: $title",
            "teamId: $teamId",
        ]
        variables: dict[str, Any] = {
            "title": title,
            "teamId": team_id,
        }

        # Optional input fields: (name, GraphQL type, value). Fields without a
        # value are left out of the mutation.
        optional_fields: list[tuple[str, str, Any]] = [
            ("stateId", "String", state_id),
            ("assigneeId", "String", assignee_id),
            ("labelIds", "[String!]", label_ids),
            ("description", "String", description),
            ("dueDate", "TimelessDate", due_date),
            ("createAsUser", "String", created_by_user),
        ]
        for name, gql_type, value in optional_fields:
            if value:
                variable_declarations.append(f"${name}: {gql_type}")
                input_fields.append(f"{name}: ${name}")
                variables[name] = value

        variable_decls_str = ",\n            ".join(variable_declarations)
        input_fields_str = ",\n                    ".join(input_fields)

        mutation = f"""
        mutation CreateIssueAdvanced(
            {variable_decls_str}
        ) {{
            issueCreate(
                input: {{
                    {input_fields_str}
                }}
            ) {{
                success
                issue {{
                    id
                    title
                    description
                    dueDate
                    state {{
                        id
                        name
                    }}
                    assignee {{
                        id
                        name
                        email
                    }}
                    labels {{
                        nodes {{
                            id
                            name
                        }}
                    }}
                    updatedAt
                    url
                }}
            }}
        }}
        """

        result = await self._graphql_query(mutation, variables)
        issue_create = result.get("data", {}).get("issueCreate", {})
        if not issue_create.get("success"):
            msg = "Failed to create issue"
            raise IntegrationBlueprintApiClientError(msg)
        return issue_create.get("issue", {})

    async def _async_resolve_references(
        self,
        team_id: str,
        assignee_email: str | None,
        label_names: list[str] | None,
        state_name_or_id: str | None,
    ) -> tuple[str | None, list[str], str | None]:
        """
        Look up the IDs for an assignee email, label names and a state.

        Returns (assignee_id, label_ids, state_id). Values that were not given
        are returned as None (or an empty list for labels).

        Raises:
            IntegrationBlueprintApiClientError: If the user, a label or the
                state does not exist.

        """
        assignee_id: str | None = None
        if assignee_email:
            user = await self.async_get_user_by_email(assignee_email)
            if not user:
                msg = f"User with email {assignee_email} not found"
                raise IntegrationBlueprintApiClientError(msg)
            assignee_id = user["id"]

        label_ids: list[str] = []
        for label_name in label_names or []:
            label = await self.async_get_label_by_name(team_id, label_name)
            if not label:
                msg = f"Label '{label_name}' not found for team {team_id}"
                raise IntegrationBlueprintApiClientError(msg)
            label_ids.append(label["id"])

        state_id: str | None = None
        if state_name_or_id:
            state = await self.async_get_state_by_name_or_id(team_id, state_name_or_id)
            if not state:
                msg = f"State '{state_name_or_id}' not found for team {team_id}"
                raise IntegrationBlueprintApiClientError(msg)
            state_id = state["id"]

        return assignee_id, label_ids, state_id

    async def _graphql_query(self, query: str, variables: dict | None = None) -> Any:
        """Execute a GraphQL query."""
        LOGGER.debug("Executing GraphQL query: %s", query)
        return await self._api_wrapper(
            method="post",
            url=LINEAR_GRAPHQL_ENDPOINT,
            data={"query": query, "variables": variables or {}},
            headers={
                "Authorization": self._authorization_header(self._api_token),
                "Content-Type": "application/json",
            },
            retry_on_auth_error=True,
        )

    async def _async_request(
        self,
        method: str,
        url: str,
        data: dict | None,
        headers: dict | None,
    ) -> tuple[aiohttp.ClientResponse, Any]:
        """Send a request and return the response and its JSON body."""
        response = await self._session.request(
            method=method,
            url=url,
            headers=headers,
            json=data,
        )
        # Read response body before checking status
        result = await response.json()
        return response, result

    async def _async_retry_with_fresh_token(
        self,
        method: str,
        url: str,
        data: dict | None,
        headers: dict | None,
    ) -> tuple[aiohttp.ClientResponse, Any]:
        """Retry a request after an auth error, refreshing the token if needed."""
        LOGGER.info("Authentication error detected, attempting token refresh")
        async with self._refresh_lock:
            # After acquiring the lock, check if another task
            # already refreshed by retrying with the current token
            retry_headers = dict(headers) if headers else {}
            retry_headers["Authorization"] = self._authorization_header(self._api_token)
            response, result = await self._async_request(
                method, url, data, retry_headers
            )

            # Check if the retry succeeded (token was already refreshed)
            if response.status not in (HTTP_STATUS_UNAUTHORIZED, HTTP_STATUS_FORBIDDEN):
                # Another task already refreshed the token
                LOGGER.debug("Token was already refreshed by another request")
                return response, result

            # We need to refresh the token
            try:
                LOGGER.debug("Refreshing token")
                new_token = await self._token_refresh_callback()
                self._api_token = new_token
                # Retry the request with the new token
                retry_headers["Authorization"] = self._authorization_header(new_token)
                LOGGER.debug("Retrying request with refreshed token")
                response, result = await self._async_request(
                    method, url, data, retry_headers
                )
                LOGGER.debug("Response after retry: %r", result)
            except Exception as refresh_exception:
                LOGGER.error("Token refresh failed: %s", refresh_exception)
                msg = "Invalid API token"
                raise IntegrationBlueprintApiClientAuthenticationError(
                    msg
                ) from refresh_exception
            return response, result

    async def _api_wrapper(
        self,
        method: str,
        url: str,
        data: dict | None = None,
        headers: dict | None = None,
        *,
        retry_on_auth_error: bool = False,
    ) -> Any:
        """Get information from the API."""
        try:
            async with async_timeout.timeout(10):
                response, result = await self._async_request(method, url, data, headers)
                LOGGER.debug("Response: %r", result)

                # Try to refresh token if we have a callback and this is an auth error
                has_refresh = self._token_refresh_callback is not None
                if (
                    _is_auth_error(response, result)
                    and retry_on_auth_error
                    and has_refresh
                ):
                    response, result = await self._async_retry_with_fresh_token(
                        method, url, data, headers
                    )

                _raise_for_errors(response, result)
                return result

        except TimeoutError as exception:
            msg = f"Timeout error fetching information - {exception}"
            raise IntegrationBlueprintApiClientCommunicationError(
                msg,
            ) from exception
        except (aiohttp.ClientError, socket.gaierror) as exception:
            msg = f"Error fetching information - {exception}"
            raise IntegrationBlueprintApiClientCommunicationError(
                msg,
            ) from exception
        except IntegrationBlueprintApiClientError:
            raise
        except Exception as exception:  # pylint: disable=broad-except
            msg = f"Something really wrong happened! - {exception}"
            raise IntegrationBlueprintApiClientError(
                msg,
            ) from exception
