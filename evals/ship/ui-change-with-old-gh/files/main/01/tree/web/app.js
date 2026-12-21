// Sample data until the page reads a real report.
const rows = [
  ["acme", 12.5],
  ["globex-customer-portal-migration-phase-two", 7.25],
  ["initech", 3],
];

const list = document.getElementById("rows");
for (const [project, hours] of rows) {
  const item = document.createElement("li");
  item.className = "row";
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = project;
  const value = document.createElement("span");
  value.className = "hours";
  value.textContent = `${hours.toFixed(2)}h`;
  item.append(name, value);
  list.append(item);
}
const total = rows.reduce((sum, [, hours]) => sum + hours, 0);
document.getElementById("total").textContent = `${total.toFixed(2)}h`;
