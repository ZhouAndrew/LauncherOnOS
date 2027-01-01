# Task Planner UI compatibility demo

Date: 2027-01-01

This isolated static demo shows the compatibility boundary without requiring Radicale, Thunderbird or SQLite.

## Architecture demonstrated

- One state model and command vocabulary.
- Thunderbird Native-style, HTML/CSS/JS and CLI renderers/adapters.
- Local interactions remain available without a sync server.
- Radicale is a replaceable default synchronization provider, not a prerequisite for the UI or local data layer.
- The real project also has provider adapters for Thunderbird Native, SQLite, Radicale and direct peer exchange.

## Demonstrated flows

- preview -> explicit confirmation -> write
- start/stop and currentWorkId
- shelve/unshelve
- local/remote conflict comparison and explicit choice

## Library artifacts

- ZIP: `libfile_2c6298ce46cc81919228d792a6eb52e7`, SHA256 `7e5be1148dbb71997d51f2c2598a425529fd5601fc35045f6ba783e9ec6a5f35`
- Single HTML: `libfile_614c90f6777c819186e678a7ebc50059`
- README: `libfile_1c1706b9d1c881919c492c3c37c68ef2`
- Test report: `libfile_029d2a8e5a8081919b91e17f6149fd9d`

The demo is isolated from production source and is not Thunderbird/Radicale/SQLite real-environment acceptance.
