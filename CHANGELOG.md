# Changelog

All notable changes to this fork of [hco/integration_linear](https://github.com/hco/integration_linear) are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Versions 0.2.0 and 0.3.0 were not released separately. They describe the state of the `jasper` branch at the commits linked at the bottom of this file. The first release of this fork is 0.4.0.

## [Unreleased]

### Changed

- The integration no longer depends on the `async_timeout` package, which Home Assistant does not guarantee on Python 3.11 and later; it uses Python's own `asyncio.timeout`.
- The coordinator receives its config entry explicitly, as Home Assistant requires for its own integrations.

## [0.5.1] - 2026-12-08

### Changed

- Renaming an item in Home Assistant now renames the Linear issue, and clearing a description or due date clears it in Linear.

### Fixed

- Editing the description or due date of an issue no longer moves it back to the first todo state. Before, an issue in for example "In Progress" was moved to the first todo state on every edit.
- Checking off or editing an item only sends the fields that changed. Before, it also resent the description and due date from the last refresh, which could overwrite changes made in Linear in the meantime.
- The `integration_linear.create_issue` action no longer fails with an `AttributeError` when a Linear entry is disabled or failed to set up; it uses a loaded entry, or shows a clear error.
- Teams, labels and workflow states are loaded beyond the first 50, so all teams appear in the setup and `create_issue` finds every label.
- The active cycle list now appears as soon as a refresh shows that the team uses cycles, also when the first request failed at startup or cycles are turned on later. A temporary error no longer empties the list.
- Links that pointed to the non-existent repository `ludeeus/integration_linear` now point to the [integration blueprint](https://github.com/ludeeus/integration_blueprint) this integration was created from.

## [0.5.0] - 2026-12-07

### Added

- The `integration_linear.create_issue` action has names, descriptions and input fields in Home Assistant's action editor.
- Issue templates for bug reports and feature requests on this fork's GitHub Issues.

### Changed

- This fork is now the maintainer and issue tracker of the integration: GitHub Issues are on, and the manifest's code owner and issue tracker point here. Fixes are still offered to hco/integration_linear.
- The integration has the category "Calendars & todos".
- Adding `integration_linear:` to `configuration.yaml` is reported as not supported; the integration is set up from the UI only.
- The Lint and Validate workflows run on the `jasper` branch, and the HACS validation no longer skips the brand check.

## [0.4.0] - 2026-12-07

### Added

- Linear logo for the integration. Home Assistant 2026.3 and later show it in Settings → Devices & services; older versions keep the generic icon.
- This changelog, and versioned releases. HACS now offers an update when a new release is published, instead of on every commit.

### Changed

- README describes this fork: installation from `JasperPlant/integration_linear`, what the fork adds, an updated feature list, and a list of planned features. The claim that issue titles can be edited is removed; the integration only updates the state, description and due date.
- The documentation link on the integration page points to this fork. The issue tracker link stays on hco/integration_linear.
- Code cleanup: `ruff check` and `ruff format` pass. The API client's request handling and the update of todo items are split into smaller functions; behaviour is unchanged.
- The Validate workflow no longer runs every night.

## [0.3.0] - 2026-11-29

### Added

- A todo list for the active cycle, for each configured team that has cycles enabled (for example `todo.linear_engineering_active_cycle`). It uses the team's todo and completed states and shows the completed issues of the whole cycle. Items added to this list are created in the active cycle. When there is no active cycle, the list is empty.

### Fixed

- Teams with more than 50 matching issues now show all of them. Issues are fetched in pages of 100 until Linear reports no next page.
- The links to Linear's API key settings in the setup and re-authentication steps no longer make the hassfest validation fail.

## [0.2.0] - 2026-11-29

### Added

- A choice between a personal API key and OAuth when setting up the integration. Setup no longer depends on the built-in OAuth app, which is not available in every Linear workspace ([hco/integration_linear#30](https://github.com/hco/integration_linear/issues/30)).
- Re-authentication for API key entries: when the key is revoked, Home Assistant asks for a new one. The new key must have access to the configured teams.
- Clear messages when OAuth setup is aborted, pointing to the API key option.
- The team name and progress in the title of the team states form, for example "Configure states for Engineering (2 of 2)".

### Fixed

- A revoked or invalid API key no longer leaves the todo lists silently empty; Home Assistant now marks the entry as needing re-authentication.
- OAuth access tokens are sent with the `Bearer` prefix, as Linear's API documentation specifies. Personal API keys are sent unchanged.
- Opening the integration's options no longer fails with a 500 error on Home Assistant 2025.12 and later.
- A reload after a failed setup no longer logs "Config entry was never loaded!".

## [0.1.0] - 2026-05-04

The version of [hco/integration_linear](https://github.com/hco/integration_linear) this fork is based on: a todo list per Linear team with configurable workflow states, creating and updating issues, the `integration_linear.create_issue` action, and setup with OAuth through a built-in OAuth app.

[Unreleased]: https://github.com/JasperPlant/integration_linear/compare/v0.5.1...jasper
[0.5.1]: https://github.com/JasperPlant/integration_linear/releases/tag/v0.5.1
[0.5.0]: https://github.com/JasperPlant/integration_linear/releases/tag/v0.5.0
[0.4.0]: https://github.com/JasperPlant/integration_linear/releases/tag/v0.4.0
[0.3.0]: https://github.com/JasperPlant/integration_linear/tree/d87821f
[0.2.0]: https://github.com/JasperPlant/integration_linear/tree/c23fedb
[0.1.0]: https://github.com/hco/integration_linear/tree/31872c0
