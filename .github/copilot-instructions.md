# Project Guidelines

## Live Testing

- The backend SubSpace-Server project is located at `~/IdeaProjects/SubSpace-Server`; use it as the live-test project unless the user specifies otherwise.
- Add or update an end-to-end live test whenever a change affects behavior that can be exercised through the live test harness.
- Exercise user-facing UI and server flows rather than calling controllers directly.
- If a live test is not feasible, explain why and add the most appropriate focused test instead.
- Follow [LIVE_TESTING.md](../LIVE_TESTING.md) for setup and live-test conventions.
