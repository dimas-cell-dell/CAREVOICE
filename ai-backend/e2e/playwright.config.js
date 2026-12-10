import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
import { resolve } from "node:path";

const origin = new URL(process.env.MEDVOICE_DEMO_ORIGIN || "http://localhost:5188");
if (origin.protocol !== "http:" || !["localhost", "127.0.0.1"].includes(origin.hostname)) {
  throw new Error("Uji fiktif memerlukan origin loopback lokal");
}
const audio = process.env.MEDVOICE_FAKE_MIC_WAV && resolve(process.env.MEDVOICE_FAKE_MIC_WAV);
if (!audio || !existsSync(audio)) throw new Error("Isi MEDVOICE_FAKE_MIC_WAV dengan rekaman fiktif PCM WAV");

export default defineConfig({
  testDir: ".",
  workers: 1,
  timeout: 540_000,
  use: {
    baseURL: origin.origin,
    channel: process.env.MEDVOICE_BROWSER_CHANNEL || undefined,
    viewport: { width: 1360, height: 850 },
    permissions: ["microphone"],
    video: process.env.MEDVOICE_SAVE_VIDEO === "1" ? "on" : "off",
    launchOptions: {
      args: [
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        `--use-file-for-fake-audio-capture=${audio}`,
      ],
    },
  },
});
