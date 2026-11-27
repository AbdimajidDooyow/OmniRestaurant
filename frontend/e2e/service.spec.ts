import { test, expect, type Page } from "@playwright/test";

const demoPassword = process.env.OMNI_DEMO_PASSWORD || "OmniDemo2026!";

test("manager navigates the mobile workspace and filters reports", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.clock.setFixedTime(new Date("2020-01-01T21:15:00Z"));
  await page.goto("/");
  await page.getByLabel("Username").fill("demo.manager");
  await page.getByLabel("Password").fill(demoPassword);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Floor plan" })).toBeVisible();
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Reports" }).click();
  const endDate = page.getByLabel("Through", { exact: true });
  await expect(endDate).toHaveValue("2020-01-02");
  await expect(endDate).toHaveAttribute("max", "2020-01-02");
  await endDate.fill("2020-01-03");
  await expect(page.getByRole("alert")).toHaveText(
    "Choose dates through today in Mogadishu.",
  );
  const audit = page.locator("section").filter({
    has: page.getByRole("heading", { name: "Recent audit activity" }),
  });
  const secondPage = page.waitForResponse(
    (response) =>
      response.url().includes("/audit/?page_size=10&page=2") && response.ok(),
  );
  await audit.getByRole("button", { name: "Next" }).click();
  await secondPage;
  await expect(audit.getByText("Page 2")).toBeVisible();
  await page.getByLabel("From", { exact: true }).fill("2020-01-01");
  await page.getByLabel("Through", { exact: true }).fill("2020-01-02");
  await expect(page.getByText("No payments in this period.")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("five staff roles complete a reservation through split settlement", async ({
  page,
}) => {
  const suffix = Date.now().toString(36),
    table = "U-" + suffix,
    guest = "Avery " + suffix;
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const dialog = page.getByRole("dialog");
  async function signIn(role: string) {
    if (await page.getByRole("button", { name: "Sign out" }).count())
      await page.getByRole("button", { name: "Sign out" }).click();
    await page.getByLabel("Username").fill("demo." + role);
    await page.getByLabel("Password").fill(demoPassword);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  }
  async function confirm(label: string, scope: ReturnType<Page["locator"]>) {
    await scope.getByRole("button", { name: label, exact: true }).click();
    await dialog.getByRole("button", { name: "Confirm", exact: true }).click();
    await expect(dialog).toHaveCount(0);
  }
  await page.goto("/");
  await expect(page.locator(".arttitle")).toHaveText("OmniRestaurant");
  await signIn("manager");
  await page.getByRole("link", { name: "Menu admin" }).click();
  await page.getByRole("button", { name: "Tables", exact: true }).click();
  await page.getByRole("button", { name: "Add record" }).click();
  await dialog.getByLabel("Table number").fill(table);
  await dialog.getByLabel("Dining area").fill("Test terrace");
  await dialog.getByLabel("Seats").fill("4");
  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(dialog).toHaveCount(0);
  const catalogTable = page.getByRole("row").filter({ hasText: table });
  await catalogTable
    .getByRole("button", { name: "Archive", exact: true })
    .click();
  await dialog.getByRole("button", { name: "Archive", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(catalogTable).toHaveCount(0);
  await page.getByLabel("Record status").selectOption("true");
  await expect(
    catalogTable.getByText("archived", { exact: true }),
  ).toBeVisible();
  await catalogTable
    .getByRole("button", { name: "Restore", exact: true })
    .click();
  await dialog.getByRole("button", { name: "Restore", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(catalogTable).toHaveCount(0);
  await signIn("host");
  const tile = page
    .locator(".tile")
    .filter({ has: page.getByText(table, { exact: true }) });
  await tile.click();
  await dialog.getByRole("button", { name: "Reserve table" }).click();
  await dialog.getByLabel("Guest name").fill(guest);
  await dialog.getByRole("button", { name: "Save reservation" }).click();
  const res = page.getByRole("row").filter({ hasText: guest });
  await confirm("Confirm booking", res);
  await confirm("Seat guests", res);
  await page.reload();
  await expect(tile).toContainText("occupied");
  await tile.click();
  await dialog.getByRole("button", { name: "Reserve table" }).click();
  const saveReservation = dialog.getByRole("button", {
    name: "Save reservation",
  });
  await expect(dialog.getByText(/Next estimated start/).first()).toBeVisible();
  await expect(saveReservation).toBeDisabled();
  const arrival = dialog.getByLabel("Arrival");
  const later = await arrival.evaluate((input) => {
    const date = new Date((input as HTMLInputElement).value);
    date.setDate(date.getDate() + 1);
    return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 16);
  });
  await arrival.fill(later);
  await expect(saveReservation).toBeEnabled();
  await expect(
    dialog.getByText(/Seating still requires actual release/),
  ).toBeVisible();
  await dialog.getByLabel("Party size").fill("5");
  await expect(
    dialog.getByText("Seats at most 4 guests.", { exact: true }).first(),
  ).toBeVisible();
  await expect(saveReservation).toBeDisabled();
  await dialog.getByRole("button", { name: "Close" }).click();
  await signIn("waiter");
  await page.getByRole("button", { name: "New order" }).click();
  await dialog
    .getByLabel("Occupied table")
    .selectOption({ label: table + " · " + guest });
  await dialog.getByLabel("Find a dish").fill("Whipped feta");
  await dialog.getByRole("button", { name: /Whipped feta/ }).click();
  await dialog.getByLabel("Quantity").fill("2");
  await dialog.getByLabel("Kitchen note").fill("Sauce apart");
  await dialog.getByRole("checkbox").first().check();
  await dialog.getByRole("button", { name: "Save draft" }).click();
  const orderSearch = page.getByRole("searchbox", { name: "Search orders" });
  await orderSearch.fill(table);
  const order = page.getByRole("row").filter({ hasText: table });
  await expect(order).toHaveCount(1);
  await orderSearch.fill("missing order " + suffix);
  await expect(
    page.getByText("No matching records.", { exact: true }),
  ).toBeVisible();
  await orderSearch.fill(table);
  await confirm("Send to kitchen", order);
  await signIn("kitchen");
  const ticket = page.locator("article").filter({ hasText: table });
  await expect(ticket).toContainText("Sauce apart");
  await confirm("Start preparation", ticket);
  await confirm("Mark ready", ticket);
  await signIn("waiter");
  await confirm("Mark served", order);
  await signIn("cashier");
  await order.getByRole("button", { name: "Generate bills" }).click();
  await dialog.getByLabel("Split method").selectOption("equal");
  await dialog.getByLabel("Discount", { exact: true }).fill("1.00");
  await dialog.getByRole("button", { name: "Generate bills" }).click();
  const bills = page
    .getByRole("row")
    .filter({ hasText: table })
    .filter({ has: page.getByRole("button", { name: "Take payment" }) });
  await expect(bills).toHaveCount(2);
  for (const method of ["cash", "mobile"]) {
    await bills.first().getByRole("button", { name: "Take payment" }).click();
    await dialog.getByLabel("Payment method").selectOption(method);
    if (method === "cash") {
      const amount = Number(
        await dialog.getByLabel("Amount", { exact: true }).inputValue(),
      );
      await dialog.getByLabel("Cash received").fill((amount + 10).toFixed(2));
      await expect(dialog.getByText("$10.00", { exact: true })).toBeVisible();
    } else {
      await expect(dialog.getByLabel("Cash received")).toHaveCount(0);
    }
    await dialog
      .getByRole("button", { name: "Confirm simulated payment" })
      .click();
    await expect(dialog).toHaveCount(0);
  }
  await page.getByLabel("Include paid").check();
  const paidRows = page
    .getByRole("row")
    .filter({ hasText: table })
    .filter({ has: page.getByRole("button", { name: "Receipts" }) });
  await expect(paidRows).toHaveCount(2);
  await paidRows.nth(0).getByRole("button", { name: "Receipts" }).click();
  await expect(dialog.getByText(/Reference [0-9a-f-]{36}/)).toBeVisible();
  await expect(dialog.getByText(/Change \$10\.00/)).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();
  await paidRows.nth(1).getByRole("button", { name: "Receipts" }).click();
  await expect(dialog.getByText(/Reference [0-9a-f-]{36}/)).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();
  await signIn("manager");
  await page.getByRole("link", { name: "Host stand" }).click();
  await expect(tile).toContainText("available");
  await tile.click();
  await dialog.getByRole("button", { name: "Seat walk-in" }).click();
  await dialog.getByLabel("Guest name").fill("Walk-in guest");
  await dialog.getByLabel("Expected visit (minutes)").fill("25");
  await dialog
    .getByRole("button", { name: "Seat guests", exact: true })
    .click();
  await expect(dialog).toHaveCount(0);
  await expect(tile).toContainText("occupied");
  await page.getByRole("link", { name: "Reports" }).click();
  await expect(
    page.getByRole("heading", { name: "Daily sales" }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});
