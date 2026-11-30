"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {
  BLACKLIST_DURATION_MS,
  FAST_ACTIVITY_INTERVAL_MS,
  isBlacklisted,
  recordCommand,
  recordRapidActivity,
  resetBlacklist,
} = require("../src/command-flood-guard");

test("warns on the third command and blocks the next one for 30 minutes", () => {
  const senderId = "flood-warning-test";
  assert.equal(recordCommand(senderId, 1000).status, "allowed");
  assert.equal(recordCommand(senderId, 2000).status, "allowed");
  assert.equal(recordCommand(senderId, 3000).status, "warning");

  const blocked = recordCommand(senderId, 4000);
  assert.equal(blocked.status, "blacklisted");
  assert.equal(blocked.blockedUntil, 4000 + BLACKLIST_DURATION_MS);
});

test("blacklist ignores any request until the 30-minute expiry", () => {
  const senderId = "flood-expiry-test";
  recordCommand(senderId, 0);
  recordCommand(senderId, 1);
  recordCommand(senderId, 2);
  recordCommand(senderId, 3);

  assert.equal(isBlacklisted(senderId, 3 + BLACKLIST_DURATION_MS - 1), true);
  assert.equal(isBlacklisted(senderId, 3 + BLACKLIST_DURATION_MS), false);
  assert.equal(recordCommand(senderId, 3 + BLACKLIST_DURATION_MS).status, "allowed");
});

test("starts a fresh flood window after 60 seconds", () => {
  const senderId = "flood-window-test";
  assert.equal(recordCommand(senderId, 0).status, "allowed");
  assert.equal(recordCommand(senderId, 1).status, "allowed");
  assert.equal(recordCommand(senderId, 60_000).status, "allowed");
});

test("warns on a rapid repeat and blacklists the next rapid activity", () => {
  const senderId = "rapid-activity-test";
  assert.equal(recordRapidActivity(senderId, 1000).status, "allowed");
  assert.equal(recordRapidActivity(senderId, 1000 + FAST_ACTIVITY_INTERVAL_MS - 1).status, "warning");

  const blockedAt = 1000 + FAST_ACTIVITY_INTERVAL_MS;
  const blocked = recordRapidActivity(senderId, blockedAt);
  assert.equal(blocked.status, "blacklisted");
  assert.equal(blocked.blockedUntil, blockedAt + BLACKLIST_DURATION_MS);
});

test("does not warn when bot mentions or commands are at least one second apart", () => {
  const senderId = "slow-activity-test";
  assert.equal(recordRapidActivity(senderId, 1000).status, "allowed");
  assert.equal(recordRapidActivity(senderId, 1000 + FAST_ACTIVITY_INTERVAL_MS).status, "allowed");
});

test("resetBlacklist frees a blocked user and clears windows", () => {
  const senderId = "reset-blacklist-test";
  recordCommand(senderId, 0);
  recordCommand(senderId, 1);
  recordCommand(senderId, 2);
  recordCommand(senderId, 3); // queda en blacklist
  assert.equal(isBlacklisted(senderId, 4), true);

  assert.equal(resetBlacklist(senderId), 1);
  assert.equal(isBlacklisted(senderId, 5), false);
});
