import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import { readJson } from "./read-json";

// The fork's app.config.js: its identity over upstream's app.json, and the
// Android version code its APK builds set (FORK.md).
const require = createRequire(import.meta.url);
const mobile = path.join(__dirname, "..");
const { expo } = readJson(path.join(mobile, "app.json"));
const appConfig = require(path.join(mobile, "app.config.js")) as (ctx: {
  config: typeof expo;
}) => typeof expo;

const evaluate = () => appConfig({ config: structuredClone(expo) });

describe("fork app identity", () => {
  const config = evaluate();
  const widgets = config.plugins.find(
    (plugin: unknown) => Array.isArray(plugin) && plugin[0] === "expo-widgets"
  );

  it("ships under the fork's IDs on both platforms", () => {
    expect(config.ios.bundleIdentifier).toBe("uk.tweakyllama.norish");
    expect(config.android.package).toBe("uk.tweakyllama.norish");
    expect(widgets[1].bundleIdentifier).toBe("uk.tweakyllama.norish.widgets");
  });

  // The share extension derives the group from the bundle ID at runtime.
  it("names the app group after the bundle ID everywhere it appears", () => {
    expect(config.ios.entitlements["com.apple.security.application-groups"]).toEqual([
      "group.uk.tweakyllama.norish",
    ]);
    expect(widgets[1].groupIdentifier).toBe("group.uk.tweakyllama.norish");
  });

  // The APK workflow refuses an APK whose app ID isn't this one.
  it("is the app ID the APK build checks for", () => {
    const workflow = readFileSync(
      path.join(mobile, "../../.github/workflows/_android-apk.yml"),
      "utf8"
    );
    expect(workflow).toContain(`APP_ID: ${config.android.package}\n`);
  });

  it("drops upstream's EAS owner and project", () => {
    expect(config.owner).not.toBe(expo.owner);
    expect(config.extra?.eas?.projectId).not.toBe(expo.extra.eas.projectId);
  });
});

describe("Android version code", () => {
  afterEach(() => {
    delete process.env.NORISH_ANDROID_VERSION_CODE;
  });

  it("is left to Expo when no build sets it", () => {
    expect(evaluate().android.versionCode).toBeUndefined();
  });

  it("takes the value an APK build sets", () => {
    process.env.NORISH_ANDROID_VERSION_CODE = "1033875";
    expect(evaluate().android.versionCode).toBe(1033875);
    expect(evaluate().android.package).toBe("uk.tweakyllama.norish");
  });

  it.each(["", "0", "007", "1e3", " 5", "2100000001"])("refuses %j", (code) => {
    process.env.NORISH_ANDROID_VERSION_CODE = code;
    expect(evaluate).toThrow("NORISH_ANDROID_VERSION_CODE");
  });
});
