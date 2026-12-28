# Bundle manifests

One file per released commit, named for that commit. Each one lists the
SHA-256 of every file in the installable bundle — `skills/` and `references/` —
plus the digest of the installer it was reviewed alongside.

A manifest is only worth something as a *local, reviewed* artifact. If you
download it from the same mutable ref as the files it describes, it verifies
nothing: one push changes both, and the hashes still agree. Get it by checking
out the commit it pins, or by diffing it against a regeneration (below).

See [`../docs/INSTALL.md`](../docs/INSTALL.md) for the install flow.

## Released manifests

| Commit | Manifest | Bundle files | `tools/install_skills.py` SHA-256 |
|---|---|---|---|
| `555707a4f2858de83147681e6ca2ecedecf03b6f` | [`555707a4…json`](555707a4f2858de83147681e6ca2ecedecf03b6f.json) | 50 | see the manifest's `installer_sha256` |
| `3f48a533eb711c5cfca5f7b3c09fe63fe25b7e89` | [`3f48a533…json`](3f48a533eb711c5cfca5f7b3c09fe63fe25b7e89.json) | 50 | see the manifest's `installer_sha256` |
| `2a3a407249316aa3d0e3917b545c7d98e26dc3c4` | [`2a3a4072…json`](2a3a407249316aa3d0e3917b545c7d98e26dc3c4.json) | 50 | see the manifest's `installer_sha256` |
| `b3d0f2ff5b94d8ad24350a0411edb0075c6fe2f7` | [`b3d0f2ff…json`](b3d0f2ff5b94d8ad24350a0411edb0075c6fe2f7.json) | 50 | see the manifest's `installer_sha256` |
| `b9575cad915e29cbe53b987492deeb716ae4b33c` | [`b9575cad…json`](b9575cad915e29cbe53b987492deeb716ae4b33c.json) | 50 | see the manifest's `installer_sha256` |
| `57c2e13153bfe4c94cc41240b59ead98ada3922e` | [`57c2e131…json`](57c2e13153bfe4c94cc41240b59ead98ada3922e.json) | 49 | see the manifest's `installer_sha256` |
| `2f325e4d5980c0e4e531071f61dc0f114e310188` | [`2f325e4d…json`](2f325e4d5980c0e4e531071f61dc0f114e310188.json) | 49 | see the manifest's `installer_sha256` |
| `170bd323b69e7fc11300d59e81097d746341eb35` | [`170bd323…json`](170bd323b69e7fc11300d59e81097d746341eb35.json) | 49 | see the manifest's `installer_sha256` |
| `43173d80720d614509bda1f7d6f9ecab676faf30` | [`43173d80…json`](43173d80720d614509bda1f7d6f9ecab676faf30.json) | 46 | see the manifest's `installer_sha256` |
| `c17088ce495190b31e9653a84908feb51bc456ec` | [`c17088ce…json`](c17088ce495190b31e9653a84908feb51bc456ec.json) | 43 | see the manifest's `installer_sha256` |

The installer digest is recorded in each manifest's `installer_sha256` field
and is what `verify` and `install` check themselves against. Read it out of the
manifest and compare before the first run:

```bash
sha256sum tools/install_skills.py
python3 -c "import json;print(json.load(open('manifests/555707a4f2858de83147681e6ca2ecedecf03b6f.json'))['installer_sha256'])"
```

Those two must agree. They are published together on purpose: the manifest you
reviewed names the verifier you reviewed, so a mismatched pair is caught rather
than silently accepted. It is a cross-check, not a root of trust — see
[`../docs/INSTALL.md`](../docs/INSTALL.md#verifying-the-installer-itself).

## Reviewing one

A manifest is a deterministic function of the checkout. Regenerate it and the
output is byte-identical, which is what makes review mechanical:

```bash
git checkout <sha>
python3 tools/make_manifest.py --checkout . --commit <sha> > /tmp/rebuilt.json
diff /tmp/rebuilt.json manifests/<sha>.json   # empty = it describes that commit
```

Then review what actually changed since the version you run today:

```bash
git diff <old-sha> <new-sha> -- skills references
```

`tests/test_install_skills.py::test_the_shipped_manifest_is_regenerable_from_this_checkout`
runs that regeneration in CI, so a skill edited without a fresh manifest fails
the build rather than shipping a manifest that describes a tree nobody has.

## Adding one (maintainers)

After the bundle change is merged and you have its commit SHA:

```bash
git checkout <sha>
python3 tools/make_manifest.py --checkout . --commit <sha> \
    --out manifests/<sha>.json
sha256sum tools/install_skills.py        # add to the table above
```

Commit the manifest on top of `<sha>`, then update the table and the examples
in `README.md` and `docs/INSTALL.md` to the new commit.

**If this release changed anything under `references/`**, repoint the pinned
self-links first, in a commit of its own, before generating the manifest: set
`SKILL_LINK_REF` in `tests/pinned_ref.py` to a commit carrying the new reference
content and re-run the freeze. `skills/**/*.md` and `references/*.md` may not
link to `main` — `test_install_skills.py` fails the build on any that do, and on
a repo where the pinned refs disagree with each other.

Two things to keep straight:

- **`tools/` is not in the bundle.** You do not download your own verifier. The
  installer comes from a reviewed checkout; the manifest only records its
  digest. Adding `tools/` to `BUNDLE_ROOTS` would let a fetched archive replace
  the thing doing the checking.
- **`manifests/` is not in the bundle either**, so adding a manifest never
  changes any hash inside one. A manifest generated before it was committed
  stays correct after.

If you change `tools/install_skills.py`, every manifest's `installer_sha256`
goes stale. Regenerate the manifest for the current bundle commit in the same
change; the test above will tell you if you forget.
