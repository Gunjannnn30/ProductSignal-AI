import { expect, test } from "@playwright/test";

test("complete product workflow (20 checks) with persistence, export, logout, and error guard", async ({
  page,
  request,
}) => {
  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });

  // Unauthenticated API access must return 401
  const unauthResp = await request.get("http://127.0.0.1:8000/api/v1/feedback");
  expect(unauthResp.status()).toBe(401);

  const unique = Date.now();
  const email = `e2e.${unique}@example.com`;
  const csvContent = [
    "feedback_id,customer_id,feedback_text,source,created_at,product_area",
    `E2E-1,cust_1,"Mobile login on iOS takes 18 seconds and times out after Face ID.",Support ticket,2026-12-10,Authentication`,
    `E2E-2,cust_2,"Android mobile login keeps timing out after MFA prompt.",Support ticket,2026-12-11,Authentication`,
    `E2E-3,cust_3,"Authentication latency on mobile slows down our field team.",Survey,2026-12-12,Authentication`,
  ].join("\n");

  // 1-2. Register isolated user & workspace
  await page.goto("/register", { waitUntil: "networkidle" });
  await page.locator("#full_name").fill("E2E Tester");
  await page.locator("#workspace_name").fill(`E2E WS ${unique}`);
  await page.locator("#reg_email").fill(email);
  await page.locator("#reg_password").fill("StrongE2EPass123!");
  await page.getByRole("button", { name: /create workspace/i }).click();

  await expect(page.getByRole("heading", { name: /Product Intelligence Overview/i })).toBeVisible({
    timeout: 20_000,
  });

  // 3-4. Import CSV with validation preview & commit
  await page.getByRole("link", { name: "Feedback", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Customer Feedback" })).toBeVisible();
  await page.getByRole("button", { name: /import csv/i }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "e2e-feedback.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(csvContent, "utf-8"),
  });
  await page.getByRole("button", { name: /preview & validate/i }).click();
  await expect(page.getByText(/3 valid/i)).toBeVisible();
  await page.getByRole("button", { name: /import records/i }).click();
  await expect(page.getByText(/Mobile login on iOS/i).first()).toBeVisible({ timeout: 10_000 });

  // 5. Run AI Classification
  await page.getByRole("button", { name: /classify new/i }).click();
  await expect(page.getByText(/Classified 3 item/i)).toBeVisible({ timeout: 15_000 });

  // 6. Correct a classification in detail drawer
  await page.getByText(/Mobile login on iOS/i).first().click();
  await expect(page.getByRole("heading", { name: "Feedback Detail" })).toBeVisible();
  await page.getByRole("button", { name: /save human correction/i }).click();
  await expect(page.getByText(/human correction/i).first()).toBeVisible();

  // 7. Cluster Themes
  await page.getByRole("link", { name: "Themes", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Semantic Themes" })).toBeVisible();
  await page.getByRole("button", { name: /run clustering/i }).first().click();
  await expect(page.getByText(/Representative Evidence/i).first()).toBeVisible({ timeout: 15_000 });

  // 8-9. Generate & Approve Insight
  await page.getByRole("link", { name: "Insights", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Product Insights" })).toBeVisible();
  await page.getByRole("button", { name: /generate from themes/i }).click();
  await expect(page.getByText(/Observed Facts/i).first()).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: /^approve$/i }).first().click();
  await expect(page.getByText(/Insight approved/i)).toBeVisible();

  // 10-11. Create Feature Proposal & Score RICE
  await page.getByRole("link", { name: "Prioritization", exact: true }).click();
  await expect(page.getByRole("heading", { name: "RICE Feature Prioritization" })).toBeVisible();
  await page.getByRole("button", { name: /new proposal/i }).click();
  await page.locator("form input[required]").first().fill("Mobile Auth Latency Fix");
  await page.getByRole("button", { name: /^create$/i }).click();
  await expect(page.getByText("Mobile Auth Latency Fix")).toBeVisible();

  await page.getByRole("button", { name: /^score$/i }).first().click();
  const numInputs = page.locator('form input[type="number"]');
  await numInputs.nth(0).fill("1000"); // Reach
  await numInputs.nth(1).fill("0.8"); // Confidence
  await numInputs.nth(2).fill("2"); // Effort
  await expect(page.getByText("800.00")).toBeVisible();
  await page.getByRole("button", { name: /save score/i }).click();
  await expect(page.getByText("800.0")).toBeVisible();

  // 12-15. Generate PRD, Edit Section, Save v2, Approve, Verify Export Markdown URL
  await page.getByRole("link", { name: "PRDs", exact: true }).click();
  await expect(page.getByRole("heading", { name: "AI PRD Studio" })).toBeVisible();
  await page.getByRole("button", { name: /generate prd/i }).first().click();
  await page.locator("form select").nth(1).selectOption({ index: 1 });
  await page.getByRole("button", { name: /generate draft/i }).click();
  await expect(page.getByText(/Version v1/i)).toBeVisible({ timeout: 15_000 });

  await page.locator("#sec-goals").fill("Reduce mobile p95 login latency after baseline measurement.");
  await page.getByRole("button", { name: /save version/i }).click();
  await expect(page.getByText("Version v2", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /versions/i }).click();
  await expect(page.getByRole("heading", { name: "Version History" })).toBeVisible();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("button", { name: /approve prd/i }).click();
  await expect(page.getByText("APPROVED", { exact: true }).first()).toBeVisible();

  // Verify Markdown export endpoint returns actual edited PRD content
  const exportHref = await page.getByRole("link", { name: /export md/i }).getAttribute("href");
  expect(exportHref).toBeTruthy();
  const exportResp = await page.request.get(exportHref!);
  expect(exportResp.status()).toBe(200);
  const mdText = await exportResp.text();
  expect(mdText).toContain("Reduce mobile p95 login latency after baseline measurement.");

  // 16-18. Create Roadmap Item, Move Next -> Now, Refresh & Verify Persistence
  await page.getByRole("link", { name: "Roadmap", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Product Roadmap" })).toBeVisible();
  await page.getByRole("button", { name: /add roadmap item/i }).click();
  await page.getByPlaceholder("Feature title").fill("Ship Mobile Login Fix");
  await page.getByRole("button", { name: /^add to roadmap$/i }).click();
  await expect(page.getByText("Ship Mobile Login Fix")).toBeVisible();

  await page.getByRole("button", { name: "Move Ship Mobile Login Fix left" }).click();
  await expect(page.getByText(/Moved to NOW/i)).toBeVisible();
  await page.reload();
  await expect(page.getByText("Ship Mobile Login Fix")).toBeVisible({ timeout: 10_000 });

  // 19. Check Analytics & AI Operations live metrics
  await page.getByRole("link", { name: "Analytics", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Product Analytics" })).toBeVisible();
  await page.getByRole("link", { name: "AI Operations", exact: true }).click();
  await expect(page.getByRole("heading", { name: "AI Operations & Observability" })).toBeVisible();
  await expect(page.getByText(/1 \/ 3 classifications/i)).toBeVisible({ timeout: 10_000 });

  // 20. Logout & verify protected route redirects back to /login
  await page.getByRole("button", { name: /exit/i }).click();
  await expect(page).toHaveURL(/\/login/);
  // Expect zero unexpected console errors during the authenticated workflow
  const unexpectedErrors = consoleErrors.filter(
    (msg) => !msg.includes("401 (Unauthorized)")
  );
  await page.goto("/feedback");
  await expect(page).toHaveURL(/\/login/, { timeout: 10_000 });

  expect(unexpectedErrors).toEqual([]);
});
