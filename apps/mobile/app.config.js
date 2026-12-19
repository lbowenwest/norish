// The app version is the release's, from the root package.json.
// @boundaries-ignore the release version lives in the root package.json
const { version } = require("../../package.json");

// This fork signs and ships its own builds, so they carry its identity, not upstream's
// (FORK.md). app.json stays as upstream has it, which keeps upstream merges clean.
// `owner` and `easProjectId` are null until `eas init` creates the fork's EAS project;
// without them EAS offers to link one.
const fork = {
  appId: "uk.tweakyllama.norish",
  owner: null,
  easProjectId: null,
};

// The share extension finds the app group as `group.` + the app's bundle ID
// (targets/share/SharedSession.swift), so the group must follow the ID.
const appGroup = `group.${fork.appId}`;

const withForkIdentity = ({ owner: _upstreamOwner, extra = {}, ...config }) => {
  const { eas: _upstreamProject, ...otherExtra } = extra;
  return {
    ...config,
    ...(fork.owner && { owner: fork.owner }),
    extra: fork.easProjectId
      ? { ...otherExtra, eas: { projectId: fork.easProjectId } }
      : otherExtra,
    ios: {
      ...config.ios,
      bundleIdentifier: fork.appId,
      entitlements: {
        ...config.ios.entitlements,
        "com.apple.security.application-groups": [appGroup],
      },
    },
    android: { ...config.android, package: fork.appId },
    plugins: config.plugins.map((plugin) =>
      Array.isArray(plugin) && plugin[0] === "expo-widgets"
        ? [
            plugin[0],
            { ...plugin[1], bundleIdentifier: `${fork.appId}.widgets`, groupIdentifier: appGroup },
          ]
        : plugin
    ),
  };
};

module.exports = ({ config }) => {
  const forked = withForkIdentity(config);
  return {
    ...forked,
    version,
    // iOS stays on the version Apple reviewed: a new one sends TestFlight builds back to review.
    ios: { ...forked.ios, version: "0.28.0" },
  };
};
