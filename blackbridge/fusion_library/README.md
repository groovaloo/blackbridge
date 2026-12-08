# Fusion library

Catalog of what's actually available in the Fusion page of this Resolve
install (16.2.8 Free) — so "what effects do we have" has one place to
check instead of relying on memory or re-exploring the app each time.

## Status as of 09/08/2026 (corrected same day)

First pass only checked the **per-user** Fusion folder
(`~/Library/Application Support/...`) and found it empty, which was
misleading. Reactor actually installs to a **system-wide** location on
macOS, `/Library/Application Support/Blackmagic Design/DaVinci
Resolve/Fusion/Reactor/` (not `~/Library/...`) — checked that path and
found a real, working, previously-synced installation (`Reactor.cfg`
has a `PrevSyncTime` from November 2025). This is very likely the
install Nuno remembered doing and struggling with — it actually
succeeded, it just lives somewhere neither of us thought to check
first.

Confirmed via `app:GetPrefs(...)` (through the bridge, same Lua context
Fusion's own Console would use) that Resolve's PathMap prefs are
already correctly pointed at it:
- `Global.Paths.Map.Reactor:` → the Deploy folder above
- `Global.Paths.Map.UserPaths:` includes `Reactor:Deploy`
- `Global.Paths.Map.Scripts:` includes `Reactor:System/Scripts`

So Fusion should already be seeing everything in `reactor_packages.json`
below without any further action. (`Global.Paths.Map.Fonts:` was NOT
updated with `UserPaths:Fonts` per the installer's own logic -- minor,
only matters if a package ships custom fonts.)

## Files

1. **`native_tools.json`** — Fusion's own built-in nodes (ship with
   every install, no Reactor needed). Not the full ~300-node list, just
   the ones actually relevant to this project's kind of work
   (compositing/masking/tracking/color/text), added as we actually use
   or investigate them.
2. **`reactor_packages.json`** — hand-curated notes on third-party Atom
   packages confirmed actually deployed on disk (Fuses, Macros, and the
   Krokodove example-comp pack). Catalog-only entries here are things
   Reactor knows about but that aren't installed/tried.
3. **`reactor_catalog_full.json`** — the ENTIRE Reactor catalog (676
   packages, generated 09/08/2026 by `parse_reactor_catalog.py` parsing
   every `.atom` file Reactor already synced locally) — name, category,
   author, real description, and a `deployed` flag. Regenerate with
   `python3 parse_reactor_catalog.py --out reactor_catalog_full.json`
   any time Reactor re-syncs. This is the ground truth; the other files
   above are curated subsets of it for quick reading.
4. **`highlights.json`** — a short hand-picked shortlist pulled from the
   full catalog, for "what's actually worth knowing about right now"
   given this project's specific needs (loops, speed ramping, glow/blur
   for the black-hole/centrifuge idea, audio-reactive Fusion nodes).

## Version-matching warning (Nuno, 09/08/2026) — read this before trusting any external source

This install is **Fusion 16.28** (confirmed live via `fusion:GetVersion()`
through the bridge — Major=16, Minor=2, Patch=8, matching Resolve's own
version exactly, since Fusion ships embedded in Resolve). Fusion has
changed a lot release to release. **Community sources (forums, wikis,
YouTube tutorials) are almost always written against whatever the
current/latest Fusion is at the time** — not this one. Before trusting
any node name, menu path, or workflow described externally, check
whether it's actually confirmed for 16.x, not just assumed.

**The one source guaranteed to match this exact install**: the manual
that shipped inside the app itself —
`/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Resources/DaVinci Resolve.pdf`
(118MB, dated 2020-11-02 — the same era as this Resolve version, ~5.2M
characters of text, includes a full Fusion section). This is the first
place to check for anything Fusion/Resolve-specific, before reaching
for VFXPedia/steakunderwater/any tutorial — those need a version check
first, this one doesn't.

## Fusion/Resolve knowledge beyond this repo

Where to look when the catalog above answers "what exists" but not "how
do I actually use Fusion/Resolve well" — **ordered by how sure we can be
they match Fusion 16.28**:

1. **The bundled `DaVinci Resolve.pdf`** (see above) — guaranteed match,
   check first.
2. **`../../docs_original/`** (inherited from this repo's base project,
   already present, not yet fully mined) — `kernels/fusion-composition-kernel.md`,
   `authoring/fuse-dctl-authoring.md`, and all of
   `authoring/setting-files/` (format, controls, category patterns,
   known gotchas) are real Fusion authoring documentation already sitting
   in this repo. Version alignment not yet verified — check before
   relying on specifics.
3. Everything below this is **unverified for version** until checked
   case by case:
- **VFXPedia** — community wiki specifically about Fusion (also
  catalogued in Reactor as `com.VFXPedia.Fuses` / `com.VFXPedia.GradientMapper`).
  `com.wesuckless.ReactorDocs` bundles documentation through Reactor itself.
- **steakunderwater.com "We Suck Less" forum** — where most of the
  Reactor ecosystem's authors actually discuss and document their tools.

## CORRECTION (10/08/2026): Fusion IS scriptable, through Fusion's own API

Everything below this line was wrong and stayed wrong for a while —
correcting it in place rather than deleting, so the mistake and the fix
are both on record.

The *Resolve* API has no ops for building/modifying a Fusion node
graph, which is true and is where the "not scriptable" claim came from.
But **Fusion has its own native scripting API** (`comp`, `tool`, the
whole `AddTool`/`ConnectInput`/`SetAttrs`/`Save` object model), and the
bridge's Lua context already has access to it (`fu`, `app`, `bmd`,
`comp` all resolve live — see the Reactor-install discovery above).
Confirmed for real: `comp:AddTool("Background", -32768, -32768)` run
through `resolve_eval` created a genuine new node in the live
composition (tool count went 5→6), and `tool:Delete()` removed it
cleanly. This means real Fusion automation — building node graphs by
code, not just pointing at manual pages — is achievable, likely as a
proper set of bridge ops (`add_fusion_tool`, `connect_fusion_tool`,
`set_fusion_tool_attrs`, ...) the same way color/timeline ops already
work. Next step, not yet done: build and test that op set.
