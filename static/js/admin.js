const resizer = document.getElementById("sidebarResizer");
const root = document.documentElement;

const savedWidth = localStorage.getItem("injahAdminSidebarWidth");
if (savedWidth) {
  root.style.setProperty("--sidebar-width", savedWidth + "px");
}

let isResizing = false;

resizer?.addEventListener("mousedown", (e) => {
  isResizing = true;
  document.body.classList.add("resizing-sidebar");
  e.preventDefault();
});

document.addEventListener("mousemove", (e) => {
  if (!isResizing) return;

  const min = 220;
  const max = 430;
  const width = Math.max(min, Math.min(max, e.clientX - 18));

  root.style.setProperty("--sidebar-width", width + "px");
  localStorage.setItem("injahAdminSidebarWidth", width);
});

document.addEventListener("mouseup", () => {
  if (!isResizing) return;
  isResizing = false;
  document.body.classList.remove("resizing-sidebar");
});
