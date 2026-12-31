# Jeni Tools for VCC / VPM

This repository publishes the [package catalog](index.json), the [release manifest](release-manifest.json)
and downloadable ZIPs. In an existing project, check the migration notes below before installing.

## VCC install

1. In VCC or ALCOM, open `Settings > Packages > Add Repository`.
2. Add `https://raw.githubusercontent.com/szyey/jeni-tools-vpm/main/index.json`.
3. Add the Jeni package you want to the project. Use the green update arrow when a newer release is available.

ALCOM and VCC share the repository list. After adding the URL once, use ALCOM's
project manager to install or update the package versions; the latest unified lilToon
release is `com.jenitool.liltoon-material-override@0.2.11`. Since `0.2.0`, Orbit contains only
the Orbit Asset Generator; Eye Wobble moved to Avatar Reactive Motion. The generic package menus use English,
descriptive paths under `Tools/Jeni Tools` (with matching
`GameObject`, `Assets/Create`, and `Jeni Tools` component roots where applicable).

Register the NDMF, Modular Avatar, lilToon, and other external repositories in each project as needed.

## Moving an existing project to the current package IDs

Close Unity and back up the whole project, including the installed packages. Work on a copy.
Projects that still use `com.suzuki-y0.jeni.*` cannot resolve those IDs from this catalog.
For tools listed in [index.json](index.json), match the suffix, for example
`com.suzuki-y0.jeni.orbit` to `com.jenitool.orbit`. The retired Preset Applicator uses
[the unified package](#liltoon-package-910-integration).

1. Record the installed versions in VCC or ALCOM. Remove the old dependents first, then their
   dependencies. For example, remove Avatar Reactive Motion and FaceTra Prefab Exporter before
   their Face Tracking Blendshape Composer dependency. For a manual installation, move only
   the old tool files out of `Assets/Jeni_tool` in the copy. Preserve generated and user assets.
2. Add the matching current packages. Check the resolved versions in `Packages/vpm-manifest.json`.
   Check that no legacy IDs remain. Keep the original project in case the old downloads are unavailable.
3. Open the copy in Unity and check compilation, Prefab and Scene references, and avatar builds.
   Keep the original until all checks pass.

## Finding the catalog revision for a release

The first 16 releases under `com.jenitool.*` were tagged one commit before the corresponding
catalog update. [catalog-history.json](catalog-history.json) maps each of those tag names to the
commit containing both the published entry and the manifest row. It records the **catalog**
revision. The source used to build the ZIP lives in a separate workspace.

Keep existing tags and ZIPs unchanged. For new releases, commit both catalog files first,
then tag that commit and upload the ZIP. Do not add exceptions to the historical mapping.

From a full Git clone with tags, run the following checks with Python 3.10 or newer.
The optional ZIP check reads local archives named `<package-id>-<version>.zip` for every
published release. It checks that Unity assets keep their GUIDs at the same package path
across versions. A file can move with its `.meta`. It also checks GUID and assembly name
collisions among the latest stable packages, including builds with SemVer metadata.

```sh
git fetch --tags
python3 -m unittest discover -s tools
python3 tools/check_release_records.py
python3 tools/check_release_records.py --zip-dir /path/to/release-zips
```

The commands above use local data after fetching the tags. In CI,
`python3 tools/check_catalog.py --base origin/main` compares against the base commit,
verifies the historical records and new tags, and checks the published downloads.
Use `--zip-dir` with that command to supply local archives, with downloads for missing ZIPs.

## Build workspace

The builder `tools/build_vpm.py`, build inputs, metadata snapshots and the verification project
live in the external `VRC_Tools` workspace. The builder produces `dist-ready/` there.
For read-only verification and `.meta` fallback it uses the first existing copy in this order:
`MCP Project/Packages/com.jenitool.<tool>`, `MCP Project/Packages/com.suzuki-y0.jeni.<tool>`,
then `MCP Project/Assets/Jeni_tool/<tool>`. As of 2026-11-25 the MCP Project still uses the
legacy `com.suzuki-y0.jeni.*` embedded package IDs; the builder reports the resolved location
and does not migrate, rename, or edit the project. Missing `.meta` GUIDs are taken from the
resolved copy or from `metadata/`.
The builder leaves the Unity project unchanged.

Each ZIP has a deterministic timestamp and is refused if the same package
version already exists with different bytes. `dist-ready/index.json` is shaped for
VCC/VPM. The public repository is [jeni-tools-vpm](https://github.com/szyey/jeni-tools-vpm),
and its index is available at
`https://raw.githubusercontent.com/szyey/jeni-tools-vpm/main/index.json`.
The `liltoon-material-override` package has the latest unified `0.2.11` release
containing the Preset Applicator sources, so new projects should install that
one package. Version `0.2.6` also clarifies the single Material Override entry,
makes Preset optional in the creation window, and explains that Build-only saves
the Avatar Root configuration while leaving existing Scene/Prefab assets untouched;
Scene apply remains the explicit alternative before Scene Preview checks the lilToon package automatically.
Standalone package 10 is retired and has no public index entries.

The [September 2026 audit](TOOL_STATIC_AUDIT.md) describes the catalog at the time of the audit.
Use [index.json](index.json) or your package manager for the versions available today.

## Release notes

- **2026-12-24:** `eye-texture-adapter@0.2.0`. Redesigned around mesh-measured eye dimension tables (center, 96-ray rim distances, UV) and unified into a single screen where project avatars, 10 bundled avatar profiles, and manual profiles are picked from the same list. Supports three pupil transfer modes, includes the source avatar name in saved PNG filenames, and fixes manual profile editing and selection-clearing issues.
- **2026-12-06:** `face-tracking-blendshape-composer@0.1.7` was [added to the catalog](https://github.com/szyey/jeni-tools-vpm/commit/58e6c57d784b6b146427bf38bf75c968b9278f87).
- **2026-11-27:** `eye-texture-adapter@0.1.7`. The tool is one tabbed window (Profile Maker and Transform) that opens on Profile Maker.
  Profiles start from a two-eye or a one-eye texture; after the first eye, the second is mirrored by shape with or without adjusting.
  Explanations are shorter and the save hint names the unfinished eye. Includes the 0.1.6 fix for warp meshes not being drawn.
- **2026-11-08:** `avatar-reactive-motion@0.1.4`. Transform motions merge into FX so they can read the VRCFT
  template's values; rotation uses quaternions and Generated PhysBone rotates around the target's pivot. Reversed
  response curves reach full strength at the input minimum, turning a Motion off releases its target, and cheek
  shapes without a transfer source no longer stop every Motion. New: pick the parameter from the template's
  expressions, and a reaction direction toggle.
- **2026-11-05:** `eye-texture-adapter@0.1.5`. Both windows are rebuilt with a cleaner look. The converter
  previews by itself, always shows what is missing, and can create the destination profile; the profile
  maker puts the canvas beside the controls, shows one step at a time, and asks before closing unsaved work.
- **2026-11-03 (fourth):** `face-tracking-blendshape-composer@0.1.6`. Opening another recipe no longer
  shows the strength value still being typed in the previous recipe; the saved values were always correct.
- **2026-11-03 (third):** `face-tracking-blendshape-composer@0.1.5`. "Create Composer Component" places
  the template again: the template Prefab no longer uses a reserved object ID that made Unity fail to load it.
- **2026-11-03 (second):** `face-tracking-blendshape-composer@0.1.4`. The LIVE preview is visible while
  NDMF previews are enabled: NDMF previews pause only while LIVE is shown and resume when it ends.
- **2026-11-03:** `face-tracking-blendshape-composer@0.1.3`. The Composer Inspector caches the full
  reference/target mesh comparison instead of repeating it on every repaint, which made it very slow on
  face meshes. Build-time validation still compares the meshes in full every time.
- **2026-10-18 (fourth batch):** `eye-texture-adapter@0.1.4`, `avatar-variant-integrator@0.1.5`.
  The windows explain the tool's purpose and terms (eye profile; canonical avatar and variants) in plain words.
- **2026-10-18 (third batch):** `avatar-y-offset@0.1.5`, `liltoon-material-override@0.2.11`,
  `orbit@0.2.4`, `avatar-reactive-motion@0.1.3`. Windows create and Inspectors adjust: each screen says so,
  windows can open existing configurations, and Avatar Y Offset no longer regenerates from the window over
  values adjusted in the Inspector.
- **2026-10-18 (second batch):** `avatar-y-offset@0.1.4`, `liltoon-material-override@0.2.10`,
  `magic-ray@0.1.5`, `orbit@0.2.3`. A field you clear by hand is no longer refilled from the selection;
  lilToon Outline Animation targets show the renderer and material slot; Orbit errors point to the
  advanced section.
- **2026-10-18:** `avatar-y-offset@0.1.3`, `liltoon-material-override@0.2.9`, `magic-ray@0.1.4`,
  `orbit@0.2.2`, `avatar-variant-integrator@0.1.4`. Windows fill the avatar from the selection,
  Magic Ray and Orbit fold optional settings, and Avatar Variant Integrator shows the next step.
- **2026-10-17:** `facetra-prefab-exporter@0.1.3`, `avatar-variant-integrator@0.1.3`,
  `avatar-y-offset@0.1.2`, `liltoon-material-override@0.2.8`, `magic-ray@0.1.3`. FaceTra Prefab Exporter
  accepts baked meshes whose base vertices FaceTra moved (eye socket option) and has a read-only Japanese
  installer Inspector; the others polish wording and labels.
- **2026-10-03:** maintenance release of every package with bug fixes and a Japanese UI cleanup
  (notably Avatar Variant Integrator analysis and Cigarette controller persistence).

## lilToon package 9/10 integration

`com.jenitool.liltoon-material-override@0.2.11` is the canonical unified
release. It includes the former Preset Applicator Runtime and Editor sources
under `Legacy/PresetApplicator/` and has no internal dependency on standalone
package 10. Package 10 is retired and absent from the public index; migrate any
project that still references that ID to package 9 `0.2.x` before resolving.
The `Legacy/PresetApplicator/` directory and its historical assembly namespace
are internal contents of package 9, not a second installed package. The
`VRC_Tools/LilToonPresetApplicator` source folder is retained only as build input
for that merged release and is never published as package 10.

The package set deliberately excludes the empty `EyeWobble` folder, legacy
`FaceTraBlendshapeComposer` documents, generated avatar assets, test fixtures,
archives, nested `.git` directories, and the source-only `Outline`, `QVPenSigner`
and `URLDisplay` folders that are not present in the MCP project. `Orbit`
contains only the Orbit Asset Generator; Avatar Reactive Motion owns the
canonical Eye Wobble component. `LilToonMaterialOverride` contains
ProbeAnchorNormalizer.

The source scope is the 13 generic Jeni tools originally mirrored from MCP
`Assets/Jeni_tool`; their read-only verification copies may now be embedded packages
under the current or legacy package IDs. The public index contains 12 package IDs after
the package 10 retirement. The empty EyeWobble folder is excluded because the canonical
implementation is in Avatar Reactive Motion. Outline, QVPenSigner, URLDisplay, and Cazalis are separate future work.

VPM does not remove the old manual installation. Check the copy for duplicate scripts
before opening Unity.

## Release checklist

1. Build in the external source workspace. Record its source revision and the
   build tooling used in the GitHub release notes.
2. Add the new ID/version to `index.json` and `release-manifest.json`. Before
   publishing, run `python3 tools/check_catalog.py --zip-dir /path/to/built/zips`.
   The verifier uses published ZIPs for versions not present in that directory.
3. Commit the catalog entries before creating the `<package-id>-<version>` tag.
   Publish the ZIP on that tag before merging the catalog PR so CI can verify
   both the tag and the public download. Keep existing version entries and ZIP
   bytes unchanged; if the bytes change, publish a new version.
4. Verify installation and Unity import/build in a fresh project. The catalog
   check does not replace Unity testing.

The [historical mapping](#finding-the-catalog-revision-for-a-release) covers the
first 16 tags. Leave their tag targets, ZIPs and catalog entries in place.

## Usage terms

This repository does not state license terms for its downloads. Contact the
maintainer to confirm the terms that apply before redistributing or modifying them.
