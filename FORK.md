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
   `N` counts up per version (a re-run on the same commit keeps its tag);
3. publishes `ghcr.io/lbowenwest/norish:<version>-tl.N` and `:latest` for amd64
   and arm64;
4. builds the APK on EAS and, with `IOS_RELEASES` set, sends an iOS build to
   TestFlight;
5. creates the GitHub Release with the APK attached.

Untick **mobile** to release only the image.

## Staying in step with upstream

Upstream publishes releases rarely but works in the open on `rc/<version>`
branches, so `main` here is upstream's newest `rc/*` branch plus this fork's
commits:

```sh
git fetch upstream
git merge upstream/rc/<newest version>   # or upstream/main once it has released
```

The fork's differences are kept small so these merges stay clean:

- `.github/workflows/fork-release.yml` and this file, which upstream doesn't have.
- `.github/workflows/_docker-build.yml`: the Docker Hub login runs only when its
  secret exists, the manifest job also logs in to GHCR, and the image's source
  label names the repository that built it.
- `apps/mobile/app.config.js`: the app's identity (bundle ID, app group, EAS
  project). `app.json` is left as upstream has it.
- `apps/mobile/eas.json`: an `apk` build profile; upstream's App Store Connect
  app ID is removed.

Upstream's own release, docs, landing, browser-image and nutrition workflows
publish to upstream's accounts. They stay in the repository but are disabled
here in Actions settings, so they don't touch the files.

## One-time setup

### GitHub

1. Enable Actions on the fork (Actions tab).
2. Disable the upstream-only workflows:
   ```sh
   for w in release-build.yml rc-release-build.yml browser-images.yml \
            docs-deploy.yml landing-deploy.yml nutrition-sources.yml; do
     gh workflow disable "$w" -R lbowenwest/norish
   done
   ```
3. After the first release, open the `norish` package under your GitHub
   profile → Packages and make it public, or give your infrastructure a token
   with `read:packages`.

### Expo (Android, and the iOS builds)

1. Create an Expo account, then in `apps/mobile` run `npx eas-cli@28.2.0 init`.
   It creates the project and prints its ID. Put the ID and your Expo username in
   `fork.easProjectId` and `fork.owner` in `app.config.js`, then commit.
2. Create the Android signing key once, interactively:
   `npx eas-cli@28.2.0 credentials -p android` (profile `apk`, then generate a
   new keystore). EAS keeps it. Every APK must be signed with this key, or
   installed copies can't update.
3. Create an access token (expo.dev → Account settings → Access tokens) and
   store it as the repository secret `EXPO_TOKEN`.

### Apple (iOS)

Needs a paid Apple Developer account. If it is an organisation account, such
as an employer's, you need the Admin role, or App Manager with access to
Certificates, Identifiers & Profiles. TestFlight then shows the organisation as
the developer.

1. In `apps/mobile`, run `npx eas-cli@28.2.0 build -p ios --profile production`
   interactively once. Sign in to Apple when asked, and let EAS register the
   bundle IDs (`uk.tweakyllama.norish`, `.share`, `.widgets`), the app group and
   the certificates.
2. Run `npx eas-cli@28.2.0 submit -p ios` interactively. It creates the app in
   App Store Connect and prints its Apple ID. Set it as
   `submit.production.ios.ascAppId` in `eas.json`, and let EAS store an App
   Store Connect API key when it offers, then commit.
3. Set the repository variable `IOS_RELEASES` to `true`.
4. In App Store Connect → TestFlight, add testers. Internal testers (up to
   100 members of the team) need no review. External testers (by email or
   public link) need Apple's beta review for each new version.

## Known differences

- The web app's "new version" notice still compares against upstream's tags,
  so it reports upstream releases.
- The Maestro flows in `apps/mobile/maestro` target upstream's `dev.norish.app`,
  so they don't match a build of this fork until their `appId` is changed.
