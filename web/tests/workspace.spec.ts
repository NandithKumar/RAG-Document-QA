import { test, expect } from "@playwright/test";
async function shot(page: import("@playwright/test").Page, name: string) {
  if (process.env.FOLIO_SHOTS) {
    await page.mouse.move(0, 0);
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page
        .locator("h1")
        .evaluate((e) => e.getBoundingClientRect().height),
    ).toBeGreaterThan(12);
    await page.screenshot({
      path: "../docs/screens/" + name + ".jpg",
      type: "jpeg",
      quality: 86,
    });
  }
}
test("revision evidence, citation navigation, comparison and download", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try sample policies" }).click();
  await page.getByLabel("Question").waitFor();
  await shot(page, "search");
  const q = page.getByLabel("Question");
  await q.fill("What is the meal allowance?");
  await page.getByRole("button", { name: "Find evidence" }).click();
  await expect(page.locator(".hit").first()).toContainText("INR 950");
  await page.locator(".hit").first().click();
  await expect(page.locator(".focus")).toContainText("INR 950");
  await shot(page, "evidence");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Numbers changed").first()).toBeVisible();
  await shot(page, "changes");
  await page.getByRole("button", { name: "Extract", exact: true }).click();
  await page.getByRole("button", { name: "Extract fields" }).click();
  await expect(
    page.getByRole("cell", { name: "INR 950", exact: true }),
  ).toBeVisible();
  await shot(page, "fields");
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "CSV", exact: true }).click();
  expect((await pending).suggestedFilename()).toBe("fields.csv");
});
test("mobile uploads, safe rendering, persistence and deletion", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Add documents" }).click();
  await (
    await chooser
  ).setFiles({
    name: "check.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Quarterly planning <b>packet</b>."),
  });
  await expect(page.getByText("1 indexed", { exact: true })).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await shot(page, "phone");
  await page.getByRole("button", { name: "Preview check.txt" }).first().click();
  await expect(page.locator(".preview")).toContainText("<b>packet</b>");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  page.on("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete check.txt" }).click();
  await expect(
    page.getByRole("button", { name: "Preview check.txt" }),
  ).toHaveCount(0);
});
test("workspace switch isolates history, unsupported query, dark theme", async ({
  page,
}) => {
  await page.goto("/");
  page.once("dialog", (d) => d.accept("Isolated"));
  await page.getByRole("button", { name: "New workspace" }).click();
  await expect(page.getByRole("option", { name: "Isolated" })).toHaveCount(1);
  await page.locator("input[type=file]").setInputFiles({
    name: "beta.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Support hours 9 to 5"),
  });
  await expect(page.getByText("beta.txt").first()).toBeVisible();
  await page.getByLabel("Question").fill("Life on Mars?");
  await page.getByRole("button", { name: "Find evidence" }).click();
  await expect(page.getByText("No supporting passage found.")).toBeVisible();
  await page.getByRole("button", { name: "Toggle theme" }).click();
  await expect(page.locator("main")).toHaveClass(/night/);
  await page.getByLabel("Workspace", { exact: true }).selectOption("local");
  await expect(page.getByText("No supporting passage found.")).toHaveCount(0);
});

test("run the synthetic retrieval evaluation from Activity", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Activity", exact: true }).click();
  const response = page.waitForResponse((r) =>
    r.url().endsWith("/api/v1/evaluation"),
  );
  await page
    .getByRole("button", { name: "Run evaluation", exact: true })
    .click();
  await expect(page.getByText("Recall@5", { exact: true })).toBeVisible();
  const measured = (await (await response).json()).recall_at_5;
  await expect(
    page.getByText((measured * 100).toFixed(1) + "%", { exact: true }).first(),
  ).toBeVisible();
  await shot(page, "evaluation");
});
