# This fork

`lbowenwest/norish` follows [upstream Norish](https://github.com/norish-recipes/norish)
and publishes its own builds: a Docker image on GHCR, an Android APK on GitHub
Releases, and an iOS app on TestFlight under our own bundle ID
(`uk.tweakyllama.norish`), so it installs next to the official app.

## Installing

**Server (Docker).** Use `ghcr.io/lbowenwest/norish` in place of
`norishapp/norish` in the Compose file from the upstream docs. Pin a release
tag such as `0.29.0-tl.1`; `latest` follows the newest fork release. The
browser images (`norishapp/obscura`, `norishapp/chromium`) stay upstream's.
`0.29.0-tl.N` is a semver prerelease, so tooling that picks tags by semver must
allow prereleases (for a Flux `ImagePolicy`, a range such as `>=0.0.0-0`).

**Android.** Download the APK from the
[latest release](https://github.com/lbowenwest/norish/releases/latest) and allow
installs from your browser when Android asks. For updates, add this repository
to [Obtainium](https://github.com/ImranR98/Obtainium), which installs each new
release's APK. The APK is built for 64-bit ARM phones.

**iOS.** Ask for an invite. Testers join through TestFlight once iOS releases
are set up (below).

## Releasing

Actions → **Fork release** → Run workflow on `main`. The run:

1. runs the same quality gates as upstream's CI;
2. tags `v<version>-tl.N`, where `<version>` is the root `package.json` version and
   `N` counts up per version;
3. publishes `ghcr.io/lbowenwest/norish:<version>-tl.N` and `:latest` for amd64
   and arm64;
4. builds and signs the APK and, with `IOS_RELEASES` set, sends an iOS build
   through EAS to TestFlight;
5. creates the GitHub Release with the APK attached.

Untick **mobile** to release only the image. A second run on the same commit
reuses the tag and release, and adds or replaces the APK.

## Test builds

To try a change on a phone or a test server before merging it, run Actions →
**Test build** with the pull request's number or a branch name. A pull request
builds as it would merge into its base, so it needs to merge cleanly; a branch
builds as it is. It builds an APK, and with **docker** ticked an image
`ghcr.io/lbowenwest/norish-test:pr-<number>` (or `:branch-<name>`), kept apart
from the release images. The run's summary says where to find them. Nothing is
tagged or released, and `latest` doesn't move.

The APK uses the release signing key and a higher build number than any build
started before it, so it installs over the current release and keeps its data
(`adb -d install -r norish-pr-12.apk` over USB, or open it on the phone). The
next release installs over it in turn, but the current release no longer does:
going back before then means uninstalling, which loses the app's data. Because
the builds use the signing key, they run only branches of this repository, not
pull requests from forks. Builds and releases share this one Android workflow
(`_android-apk.yml`). It signs in a separate job that runs none of the branch's
code, and refuses a commit that lacks the fork's `app.config.js`, such as a
branch still on upstream's 0.28 (rebase it, or build its pull request).

Builds from before this fork's app ID, such as `dev.norish.app` APKs sideloaded
from an older branch, are a different app to Android. They don't update to
`uk.tweakyllama.norish`, and the two keep separate data.

Old test images stay in the `norish-test` package until deleted from its page
under your GitHub profile → Packages.

## Staying in step with upstream

Upstream publishes final releases (`v0.29.0`) every few weeks and works between
them on `rc/<version>` branches, which it squash-merges into its `main`. An rc's
commits and the release made from it are different commits with the same
changes, so the fork takes only one of them:

- **Now:** `main` is upstream's `rc/0.29.0` at `v0.29.0-rc.10` (`169abc907`), plus
  this fork's commits.
- **Once, when upstream ships `v0.29.0`:** move the fork's commits onto it (below)
  and force-push `main`.
- **From then on:** merge each upstream release tag (`v0.30.0`, `v0.31.0`, …) into
  `main` through a sync pull request. Never merge upstream's `rc/*` branches or
  `-rc.N` tags, and never force-push `main` again.

### Keep upstream's tags out of the fork

Upstream's tags never go to `origin`. Upstream's release workflows and ours both
find tags by name, and the fork's tags and GitHub Releases should be its own. Set
the `upstream` remote, once per clone, to fetch upstream's tags into a namespace
`git push --tags` doesn't touch, and delete the copies a plain fetch already made:

```sh
git config remote.upstream.tagOpt --no-tags
git config --add remote.upstream.fetch '+refs/tags/*:refs/upstream-tags/*'
git tag -d $(git tag -l | grep -v -- '-tl\.')   # keeps only the fork's own tags
git fetch upstream
```

Upstream's release `v0.30.0` is then `upstream-tags/v0.30.0`. Never run
`git fetch --tags upstream`: `--tags` overrides the setting and puts upstream's
tags back in `refs/tags`, where a `git push --tags` would publish them. If it
happens, run the `git tag -d` line again.

### The one-time move onto v0.29.0

First check how upstream released it. If upstream merged `rc/0.29.0` rather than
squashing it, the release already contains the rc's commits: there is nothing
to move, and `v0.29.0` syncs like any later release (below), with no force-push.

```sh
git fetch --multiple upstream origin
git merge-base --is-ancestor 169abc907 upstream-tags/v0.29.0 && echo "merged: sync normally"
```

Otherwise, move the fork's commits onto the release. Keep `main` as it was on a
branch first, since branches cut from it need it later:

```sh
git push origin origin/main:refs/heads/archive/main-on-rc-0.29.0
git switch -C sync/v0.29.0 origin/main
git rebase --onto upstream-tags/v0.29.0 169abc907
git push -u --force origin sync/v0.29.0
```

The rebase replays the fork's commits one by one, including those from merged
pull requests, so `main` comes out as a straight line on `v0.29.0`. A pull
request merged with conflicts has those conflicts to resolve again, since the
merge commit that held the resolution isn't replayed.

Run a **Test build** of `sync/v0.29.0` and try it. Then replace `main` with it.
The lease refuses the push if anything merged into `main` since the archive
branch was made, so nothing is lost. If it refuses, start again from the top,
which moves the archive branch forward to the new `main`:

```sh
git push --force-with-lease=main:origin/archive/main-on-rc-0.29.0 origin sync/v0.29.0:main
```

Then update the "Now" line above, since `main` is on `v0.29.0`.

### Each later release

```sh
git fetch --multiple upstream origin
git switch -C sync/v0.30.0 origin/main
git merge --no-ff upstream-tags/v0.30.0   # resolve any conflicts and commit
git push -u origin sync/v0.30.0
```

Open a pull request into `main`, run a **Test build** of it, and merge it with
**Create a merge commit**. Squash or rebase merging would drop upstream's history
from `main`, and the next sync would conflict on everything again. Then release
as usual.

### Bringing older branches along

A branch cut from an older `main` moves onto the current one with
`git rebase origin/main`. That includes branches still on upstream's 0.28
`main`. The exception is a branch cut from `main` while it sat on
`rc/0.29.0`, whose base the one-time move replaced. After the move it needs
`git rebase --onto origin/main origin/archive/main-on-rc-0.29.0 <branch>`. Resolve
conflicts where upstream changed the same code, and move any release-note entry
to the page of the version `main` is now on, since the earlier pages are frozen.

### What the fork changes

The fork's commits keep to a few files so syncs stay small:

- `.github/workflows/fork-release.yml`, `test-build.yml`, `_android-apk.yml` and
  this file, which upstream doesn't have.
- `.github/workflows/_docker-build.yml`: it can build a given commit, the Docker
  Hub login runs only when its secret exists, the manifest job also logs in to
  GHCR, and the image's source label names the repository that built it.
- `apps/mobile/app.config.js`: the app's identity (bundle ID, app group, EAS
  project) and the Android build number, tested in
  `apps/mobile/__tests__/fork-config.test.ts`. `app.json` is left as upstream
  has it.
- `apps/mobile/eas.json`: a `fork` submit profile for the fork's App Store
  Connect app.

Upstream's own release, docs, landing, browser-image and nutrition workflows
publish to upstream's accounts. They stay in the repository but are disabled
here in Actions settings, so they don't touch the files.

## One-time setup

### GitHub

1. Put the fork's `main` on this work. It fast-forwards from upstream's 0.28
   `main`:
   ```sh
   git push origin fork/release-pipeline:main
   ```
2. Enable Actions on the fork (Actions tab).
3. Disable the upstream-only workflows:
   ```sh
   for w in release-build.yml rc-release-build.yml browser-images.yml \
            docs-deploy.yml landing-deploy.yml nutrition-sources.yml; do
     gh workflow disable "$w" -R lbowenwest/norish
   done
   ```
4. After the first release, open the `norish` package under your GitHub profile
   → Packages and make it public, or give your infrastructure a token with
   `read:packages`. Do the same for `norish-test` after the first test image, if
   a test server pulls it.

### Android signing key

Every APK, release or test, is signed with one PKCS12 key held in two repository
secrets. Make one if you don't have one already:

```sh
keytool -genkeypair -storetype PKCS12 -keystore norish-release.p12 \
  -alias norish -keyalg RSA -keysize 4096 -validity 10000
base64 -i norish-release.p12 | gh secret set NORISH_ANDROID_KEYSTORE_B64 -R lbowenwest/norish
gh secret set NORISH_ANDROID_KEYSTORE_PASSWORD -R lbowenwest/norish
```

Keep the `.p12` file and its password somewhere safe outside the repository.
Android installs an update only when it is signed with the same key, so losing
it means everyone uninstalls the app (and its data) to move to a new one.

### Expo (iOS builds)

1. Create an Expo account, then in `apps/mobile` run `npx eas-cli@28.2.0 init`.
   It creates the project and prints its ID, then stops with an error because
   it can't write to `app.config.js`. Put the ID and your Expo username in
   `fork.easProjectId` and `fork.owner` in `app.config.js`. Discard the
   reformatting it leaves in `app.json` (`git checkout apps/mobile/app.json`),
   then commit.
2. Create an access token (expo.dev → Account settings → Access tokens) and
   store it as the repository secret `EXPO_TOKEN`.

### Apple (iOS)

Needs a paid Apple Developer account. On an organisation account, such as an
employer's, the App Store Connect API key the builds submit with can only be
created by the Account Holder or an Admin. With a lesser role, ask an Admin for
that step. TestFlight then shows the organisation as the developer.

1. In `apps/mobile`, run `npx eas-cli@28.2.0 build -p ios --profile production`
   interactively once. Sign in to Apple when asked, and let EAS register the
   bundle IDs (`uk.tweakyllama.norish`, `.share`, `.widgets`), the app group and
   the certificates.
2. Run `npx eas-cli@28.2.0 submit -p ios --profile fork` interactively. It creates
   the app in App Store Connect and prints its Apple ID, and offers to set up an
   App Store Connect API key: accept. Set the ID in `eas.json` as
   `"fork": { "ios": { "ascAppId": "<id>" } }` under `submit`, and commit.
   (`production` there is upstream's app.)
3. Set the repository variable `IOS_RELEASES` to `true`.
4. In App Store Connect → TestFlight, add testers. Internal testers (up to
   100 members of the team) need no review. External testers (by email or
   public link) need Apple's beta review for each new version.

## Known differences

- iOS builds keep upstream's fixed version number (`0.28.0` in `app.config.js`),
  so external testers aren't sent back through review with each release. Android
  takes the `package.json` version, so every `-tl.N` APK of one version shows the
  same version name, while its build number still counts up.
- The app keeps upstream's `norish://` link scheme, because the server trusts it
  for sign-in. With the official app also installed on Android, a sign-in
  redirect may ask which app to open.
- The web app's "new version" notice still compares against upstream's tags,
  so it reports upstream releases.
- The Maestro flows in `apps/mobile/maestro` target upstream's `dev.norish.app`,
  so they don't match a build of this fork until their `appId` is changed.
