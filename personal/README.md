# Personal stable channel (Todysheep/rakazo only)

`personal-stable` is the integration branch, **not** a production pointer. It starts at
upstream v0.28.1 with the native attachment and Responses optional-field changes. The
upstream PR branches and the fork's `main` are independent.

An operator-side watcher compares the latest published stable release with the fork.
Run `python3 -B personal/test_sync.py` then `python3 personal/sync.py` for a dry run
from a trusted control checkout. `--apply` merges clean changes into a two-parent commit
without checking out upstream code. It never force-pushes. Merge conflicts and updates
to automation stop integration and open a deduplicated issue **on the fork**. Review
these manually; do not grant a workflow broader permissions just to bypass a conflict.

## Publication gates

1. Verify the candidate preserves the local features, run the scoped media, provider
   and updater tests plus adapter and updater type checks on that exact commit.
2. Dispatch `publish-server-image.yml` at the reviewed commit via its branch. Verify the
   run's head SHA, success, and the published `app`, `computer`, and `updater` images
   at `ghcr.io/todysheep/rakazo/<image>:sha-<40 hex>`. Confirm ARM64 manifests and
   pull access from the deployment before promotion. A successful merge alone is not
   approval to deploy. Do not use a moving `latest` tag.
3. Only after validation publish a new immutable `personal-vX.Y.Z` tag at that commit.
   The version is local and strictly increasing; record the upstream base separately.
   Plain upstream `v*` tags and release candidates are ignored by this updater.
4. Initial migration is a separate operator action: save a backup, retain the previous
   images, verify rollback and start a matching, SHA-pinned app, computer and personal
   updater with scheduling off. Check the supervisor and the release baseline, then
   enable scheduling. Never mix the personal and official managed image repositories.
   The updater does not replace itself. It must be upgraded separately when needed.
