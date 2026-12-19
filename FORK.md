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
release's APK.

**iOS.** Ask for an invite. Testers join through TestFlight once iOS releases
are set up (below).

## Releasing

Actions → **Fork release** → Run workflow on `main`. The run:

1. runs the same quality gates as upstream's CI;
2. tags `v<version>-tl.N`, where `<version>` is the root `package.json` version and
   `N` counts up per version;
3. publishes `ghcr.io/lbowenwest/norish:<version>-tl.N` and `:latest` for amd64
   and arm64;
4. builds the APK on EAS and, with `IOS_RELEASES` set, sends an iOS build to
   TestFlight;
5. creates the GitHub Release with the APK attached.

Untick **mobile** to release only the image. A second run on the same commit
reuses the tag and release, and adds or replaces the APK.

## Staying in step with upstream

Upstream publishes releases rarely but works in the open on `rc/<version>`
branches, so `main` here is upstream's newest `rc/*` branch with this fork's
commits on top. The branch `upstream-base` records which upstream commit that is.

Upstream squash-merges each rc into its `main` and cuts the next rc from there,
so a new rc doesn't contain the old one's commits, and merging it would
conflict on everything the old rc changed. Instead, move the fork's commits
onto the new base:

```sh
git fetch --multiple upstream origin
git switch main
git merge --ff-only origin/main   # start from what GitHub has, or the push drops it
git rebase --onto upstream/rc/<newest version> origin/upstream-base
git push --atomic --force-with-lease origin \
  main upstream/rc/<newest version>:refs/heads/upstream-base
```

The same steps pick up new commits on the current rc. Rebase any open fork
branches onto the new `main` afterwards.

The fork's commits keep to a few files so the rebase stays clean:

- `.github/workflows/fork-release.yml` and this file, which upstream doesn't have.
- `.github/workflows/_docker-build.yml`: the Docker Hub login runs only when its
  secret exists, the manifest job also logs in to GHCR, and the image's source
  label names the repository that built it.
- `apps/mobile/app.config.js`: the app's identity (bundle ID, app group, EAS
  project). `app.json` is left as upstream has it.
- `apps/mobile/eas.json`: an `apk` build profile, and a `fork` submit profile
  for the fork's App Store Connect app.

Upstream's own release, docs, landing, browser-image and nutrition workflows
publish to upstream's accounts. They stay in the repository but are disabled
here in Actions settings, so they don't touch the files.

## One-time setup

### GitHub

1. Put the fork's `main` on upstream's rc with the fork's commits, and record
   that base. The fork branch was cut from `upstream/rc/0.29.0` at `169abc907`:
   ```sh
   git push --atomic --force-with-lease origin \
     fork/release-pipeline:main 169abc907:refs/heads/upstream-base
   ```
2. Enable Actions on the fork (Actions tab).
3. Disable the upstream-only workflows:
   ```sh
   for w in release-build.yml rc-release-build.yml browser-images.yml \
            docs-deploy.yml landing-deploy.yml nutrition-sources.yml; do
     gh workflow disable "$w" -R lbowenwest/norish
   done
   ```
4. After the first release, open the `norish` package under your GitHub
   profile → Packages and make it public, or give your infrastructure a token
   with `read:packages`.

### Expo (Android, and the iOS builds)

1. Create an Expo account, then in `apps/mobile` run `npx eas-cli@28.2.0 init`.
   It creates the project and prints its ID, then stops with an error because
   it can't write to `app.config.js`. Put the ID and your Expo username in
   `fork.easProjectId` and `fork.owner` in `app.config.js`. Discard the
   reformatting it leaves in `app.json` (`git checkout apps/mobile/app.json`),
   then commit.
2. Create an access token (expo.dev → Account settings → Access tokens) and
   store it as the repository secret `EXPO_TOKEN`.

The first Android build generates the signing key, and EAS keeps it. Every APK
is signed with it, so installed copies update in place. Don't delete it from
EAS.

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
