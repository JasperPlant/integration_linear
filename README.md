> **Note:** This integration is still a work in progress. Features and configuration options may change in future updates. There might be bugs :D

# Linear Integration for Home Assistant

> **This is a fork** of [hco/integration_linear](https://github.com/hco/integration_linear) by Jasper Plantinga. The `jasper` branch contains fixes and features that are offered upstream but not merged yet, such as setting up with a personal API key ([hco/integration_linear#30](https://github.com/hco/integration_linear/issues/30)), loading all issues, and a todo list for the active cycle. Install this fork if you need those now; otherwise use the original repository.

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

Integrate your Linear workspace with Home Assistant to manage your project issues directly from your smart home dashboard. This integration creates Todo list entities for each Linear team, allowing you to view, create, update, and complete issues without leaving Home Assistant.

## Features

- **Todo List Integration**: View your Linear issues as todo items in Home Assistant's native Todo list interface
- **Multi-Team Support**: Configure multiple Linear teams, each appearing as a separate todo list entity
- **Active Cycle List**: For teams that use cycles, an extra todo list shows only the issues in the current cycle. Items you add there go into the active cycle
- **All Issues Loaded**: Issues are fetched page by page, so teams with more than 50 matching issues show all of them
- **Create Issues**: Add new issues directly from Home Assistant
- **Update Issues**: Rename issues and change or clear descriptions and due dates. Only the fields you change are sent to Linear
- **Status Management**: Mark issues as completed or move them back to todo status
- **Configurable Workflow States**: Map your Linear workflow states to todo/completed/removed statuses
- **Advanced Issue Creation**: The `integration_linear.create_issue` action sets assignee, labels, state and due date (see below)
- **API Key or OAuth**: Set up with a personal API key (works in every workspace) or with OAuth
- **Re-authentication**: When an API key is revoked, Home Assistant asks for a new one instead of silently showing empty lists
- **Linear Logo**: Shown in Home Assistant 2026.3 and later

### Planned

Ideas for later. Not built yet:

- **Cycle sensors**: cycle number, start and end date, progress, and the number of open and completed issues
- **Cycle calendar**: a calendar entity with cycles, for automations at the start or end of a cycle
- **Create in the current cycle**: an option for `integration_linear.create_issue` to add the issue to the active cycle
- **OAuth via Application Credentials**: each user registers their own Linear OAuth app in Home Assistant, which also makes re-authentication for OAuth entries possible
- **Token refresh in the options**: refresh the OAuth access token before changing the options of an OAuth entry
- **Towards Home Assistant Core** (long term): a separate Python library on PyPI, tests, and the domain `linear`

## Installation

This integration is not available in the HACS default store, but you can install it as a custom repository.

### Prerequisites

- Home Assistant 2025.11 or later
- [HACS](https://hacs.xyz/) installed and configured

### Installing via HACS (Custom Repository)

1. **Open HACS** in your Home Assistant interface
2. Click on the **three dots** (⋮) in the top right corner
3. Select **"Custom repositories"**
4. Enter the following information:
   - **Repository**: `https://github.com/JasperPlant/integration_linear`
   - **Category**: Select **"Integration"**
5. Click **"ADD"**
6. Return to the HACS **Integrations** page
7. Search for **"Linear Integration"**
8. Click on the integration and then click **"Download"**
9. **Restart Home Assistant** to activate the integration

This fork publishes versioned releases. HACS installs the latest release and offers an update when a new one is published. See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.

### Manual Installation

If you prefer to install manually:

1. Download the source code of the latest version from the [releases page](https://github.com/JasperPlant/integration_linear/releases)
2. Extract the `custom_components/integration_linear` folder
3. Copy it to your Home Assistant `custom_components` directory
4. Restart Home Assistant

## Configuration

### Getting Your Linear API Key

1. In Linear, open **Settings** → **Account** → **Security & access** ([linear.app/settings/account/security](https://linear.app/settings/account/security))
2. Under **Personal API keys**, create a new key
3. Give it a name (e.g., "Home Assistant")
4. Copy the generated key (you'll only see it once!)

### Setting Up the Integration

1. In Home Assistant, go to **Settings** → **Devices & Services**
2. Click **"Add Integration"**
3. Search for **"Linear Integration"** and select it
4. Choose how to connect:
   - **Personal API key (recommended)**: enter the API key you created above. This works in every Linear workspace.
   - **OAuth (sign in with Linear)**: sign in through Linear in your browser. This uses the integration's built-in Linear OAuth app. If Linear shows _"Could not find OAuth client with clientId …"_, that app is not available in your workspace. Close the setup dialog in Home Assistant and start again with an API key.
5. Select the **teams** you want to integrate
6. For each team, configure:
   - **Todo States**: Select one or more workflow states that represent active/incomplete issues
   - **Completed State**: Select the workflow state that represents completed issues (e.g., "Done")
   - **Removed State**: Select the workflow state for removed/cancelled issues (e.g., "Cancelled")
7. Click **"Submit"** to complete the setup

The integration will automatically create a todo list entity for each configured team (e.g., `todo.linear_engineering`, `todo.linear_design`).

For teams that use cycles, it also creates a todo list for the active cycle (e.g., `todo.linear_engineering_active_cycle`). This list uses the same todo and completed states as the team list, and shows the completed issues of the whole cycle. Items you add to this list are added to the active cycle. When there is no active cycle, the list is empty.

## Usage

### Viewing Issues

Once configured, you can view your Linear issues in Home Assistant:

- **Lovelace UI**: Add a Todo card to your dashboard
- **Entities**: Each team appears as a `todo.linear_<team_name>` entity
- **States**: Issues in "todo states" appear as incomplete, issues in "completed state" appear as completed

### Creating Issues

You can create new Linear issues directly from Home Assistant:

1. Open the todo list entity for your team
2. Click **"Add item"** or use the create todo service
3. Enter the issue title
4. Optionally add a description and due date
5. The issue will be created in Linear with the first configured "todo state"

### Updating Issues

- **Mark as Complete**: Check off an issue to move it to the "completed state" in Linear
- **Update Description**: Edit the description directly in the todo list
- **Change Due Date**: Update the due date, and it will sync to Linear
- **Reopen**: Uncheck a completed issue to move it back to the first "todo state"

### Creating Issues with Advanced Features

The integration provides a custom service `integration_linear.create_issue` that offers more features than the standard todo creation:

```yaml
service: integration_linear.create_issue
data:
  team_identifier: "ENG" # Team identifier (e.g., "ENG", "DESIGN") - easier than team_id
  title: "Fix critical bug"
  description: "This is a critical bug that needs immediate attention"
  assignee_email: "user@example.com" # Assigns to user with this email (must exist)
  label_names: # Adds labels by name (must exist)
    - "bug"
    - "critical"
  state_name_or_id: "In Progress" # Sets status by name or ID
  due_date: "2025-12-31" # Optional due date (YYYY-MM-DD format)
```

**Service Parameters:**

- `team_id` or `team_identifier` (one required):
  - `team_id`: The Linear team ID (UUID) where the issue will be created
  - `team_identifier`: The team identifier/prefix (e.g., "ENG", "DESIGN") - much easier to use!
- `title` (required): The issue title
- `assignee_email` (optional): Email address of the user to assign. If the user doesn't exist, the service will throw an error.
- `label_names` (optional): List of label names to add to the issue. All labels must exist for the team, otherwise an error is thrown.
- `state_name_or_id` (optional): The workflow state name or ID to set. If the state doesn't exist, an error is thrown.
- `description` (optional): Issue description
- `due_date` (optional): Due date in YYYY-MM-DD format
- `entry_id` (optional): Config entry ID if you have multiple Linear integrations configured

**Note:** You can use either `team_id` or `team_identifier`, but not both. The `team_identifier` is the team's issue prefix (like "ENG" for Engineering), which is much easier to remember than a UUID.

### Automations

You can use the todo entities in automations:

```yaml
automation:
  - alias: "Notify when Linear issue is completed"
    trigger:
      - platform: state
        entity_id: todo.linear_engineering
        to: "completed"
    action:
      - service: notify.mobile_app
        data:
          message: "Linear issue completed!"

  - alias: "Create Linear issue from sensor"
    trigger:
      - platform: numeric_state
        entity_id: sensor.temperature
        above: 30
    action:
      - service: integration_linear.create_issue
        data:
          team_identifier: "ENG" # Use team identifier instead of team_id
          title: "Temperature too high"
          description: "Temperature sensor {{ states('sensor.temperature') }}°C exceeded threshold"
          assignee_email: "admin@example.com"
          label_names:
            - "alert"
            - "temperature"
          state_name_or_id: "Todo"
```

## Troubleshooting

### Integration Not Appearing

- Ensure you've restarted Home Assistant after installation
- Check that the integration is in `custom_components/integration_linear`
- Verify HACS installation if using custom repository method

### Authentication Errors

- **"Could not find OAuth client with clientId …"** during setup: the built-in OAuth app is not available in your Linear workspace. Close the setup dialog and add the integration again, this time with a personal API key.
- If your API key is revoked or deleted, Home Assistant shows a **re-authentication** request for the Linear entry. Open it and enter a new API key from the same Linear account. The key must have access to the teams you configured.
- OAuth entries cannot be re-authenticated yet. Remove the entry and add it again, or switch to an API key.

### Issues Not Syncing

- Check the Home Assistant logs for any error messages
- Verify your team and state configurations are correct
- Ensure the selected states exist in your Linear workspace

### No Issues Showing

- Verify that you have issues in the selected "todo states" or "completed state"
- Check that the team selection includes teams with issues
- Review the coordinator update interval in the integration settings

## Support

- **Issues**: report bugs or request features on [GitHub Issues](https://github.com/JasperPlant/integration_linear/issues) of this fork
- **Original integration**: fixes from this fork are also offered to [hco/integration_linear](https://github.com/hco/integration_linear) as pull requests
- **Documentation**: this README; the original is at [hco/integration_linear](https://github.com/hco/integration_linear)

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details. The original integration is by [hco](https://github.com/hco); this fork keeps that license.

The Linear name and logo are trademarks of Linear. This integration is not affiliated with or endorsed by Linear.
