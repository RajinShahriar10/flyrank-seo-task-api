import { Inngest } from "inngest";

export const inngest = new Inngest({
  id: "decision-flow",
  name: "Decision Flow",
  isDev: process.env.INNGEST_DEV === "1",
});
