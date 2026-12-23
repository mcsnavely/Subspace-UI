# Project Guidelines

## Live Testing

- The backend SubSpace-Server project is located at `~/IdeaProjects/SubSpace-Server`; use it as the live-test project unless the user specifies otherwise.
- Keep every supported user-facing workflow covered by a live end-to-end test. Add or update its scenario and the live-test inventory in the same change.
- Exercise user-facing UI and server flows rather than calling controllers directly.
- If a live test is not feasible, explain why and add the most appropriate focused test instead.
- Follow [LIVE_TESTING.md](../LIVE_TESTING.md) for setup and live-test conventions.
