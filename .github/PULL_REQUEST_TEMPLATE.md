## User problem

<!-- What Blender task or contributor pain does this change address? -->

## Owning skill and boundary

- Owning skill:
- Related skills checked for overlap:
- What this skill owns / leaves to another skill:
- Operation contract updated (inputs, result, effects, prerequisites, live/headless path):

## Change summary

<!-- Describe the behavior change. Mention scripts, references, routing, or shared sources changed. -->

## Scene and file effects

- Reads:
- Creates or updates:
- Deletes or destructive operations (and safeguards/backup behavior):
- Default behavior is read-only or explicitly describes its mutations:

## Verification

- [ ] `python3 tools/validate_skills.py`
- [ ] `python3 tools/sync_shared.py --check` (if shared helpers changed)
- [ ] `python3 tools/sync_agents.py --check` (if installer targets changed)
- [ ] Relevant Blender-backed tests on 5.3; compatibility with Blender 5.2 LTS verified or limitation documented
- [ ] Geometry changes include numerical asset QA and visual review

MCP/live capability tested (if relevant):

- Capability and server/version:
- Blender version and OS:
- Result and limitations:

<!-- Keep MCP optional and capability-based. Do not claim untested server compatibility. -->
