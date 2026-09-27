/**
 * Daily — front-end behaviour.
 *
 * This file never talks to the database directly. It only:
 *  - toggles the light/dark theme and remembers it in localStorage
 *  - opens/closes the composer panel and confirm dialog (pure UI state)
 *  - fills the composer form with existing data when editing
 *  - plays a small animation before letting a checkbox form submit
 *
 * All actual data changes still go through normal HTML <form method="POST">
 * submissions to Flask — this script just makes those interactions feel nice.
 */

document.addEventListener("DOMContentLoaded", () => {
  initThemeToggle();
  initComposer();
  initConfirmDialog();
  initReminderCheckboxes();
  initEntranceAnimations();
  initCursorGlow();
  initFabSparkles();
});

/* ---------------------------------------------------------------------- */
/* THEME TOGGLE                                                            */
/* ---------------------------------------------------------------------- */

function initThemeToggle() {
  const root = document.documentElement;
  const toggle = document.getElementById("themeToggle");

  const saved = localStorage.getItem("daily-theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initial = saved || (prefersDark ? "dark" : "light");

  applyTheme(initial);

  toggle.addEventListener("click", () => {
    const current = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const next = current === "dark" ? "light" : "dark";
    applyTheme(next);
    localStorage.setItem("daily-theme", next);
  });

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    toggle.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    toggle.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }
}

/* ---------------------------------------------------------------------- */
/* COMPOSER PANEL (new/edit note & reminder)                              */
/* ---------------------------------------------------------------------- */

function initComposer() {
  const scrim = document.getElementById("composerScrim");
  const closeBtn = document.getElementById("composerClose");

  const noteForm = document.getElementById("noteForm");
  const reminderForm = document.getElementById("reminderForm");
  const title = document.getElementById("composerTitle");

  const noteCancelBtn = document.getElementById("noteCancelBtn");
  const reminderCancelBtn = document.getElementById("reminderCancelBtn");

  function openComposer() {
    scrim.classList.add("is-open");
    document.body.style.overflow = "hidden";
  }

  function closeComposer() {
    scrim.classList.remove("is-open");
    document.body.style.overflow = "";
  }

  function showNoteForm(mode, data) {
    title.textContent = mode === "edit" ? "Edit note" : "New note";
    noteForm.style.display = "flex";
    reminderForm.style.display = "none";

    noteForm.reset();
    document.getElementById("noteDeleteBtn").style.display = "none";

    if (mode === "edit" && data) {
      noteForm.action = `/notes/edit/${data.id}`;
      document.getElementById("noteTitle").value = data.title || "";
      document.getElementById("noteContent").value = data.content || "";
      document.getElementById("noteReminderDate").value = data.reminderDate || "";
      document.getElementById("noteReminderTime").value = data.reminderTime || "";
      document.getElementById("noteImportant").checked = data.important === "1";

      const deleteBtn = document.getElementById("noteDeleteBtn");
      deleteBtn.style.display = "inline-flex";
      deleteBtn.onclick = () => {
        closeComposer();
        openConfirm({
          confirmTitle: "Delete note?",
          confirmBody: `“${data.title}” will be removed for good.`,
          action: `/notes/delete/${data.id}`,
        });
      };
    } else {
      noteForm.action = "/notes/create";
    }

    openComposer();
  }

  function showReminderForm(mode, data) {
    title.textContent = mode === "edit" ? "Edit reminder" : "New reminder";
    reminderForm.style.display = "flex";
    noteForm.style.display = "none";

    reminderForm.reset();
    document.getElementById("reminderDeleteBtn").style.display = "none";

    if (mode === "edit" && data) {
      reminderForm.action = `/reminders/edit/${data.id}`;
      document.getElementById("reminderTitle").value = data.title || "";
      document.getElementById("reminderDescription").value = data.description || "";
      document.getElementById("reminderDate").value = data.date || "";
      document.getElementById("reminderTime").value = data.time || "";
      document.getElementById("reminderImportant").checked = data.important === "1";

      const deleteBtn = document.getElementById("reminderDeleteBtn");
      deleteBtn.style.display = "inline-flex";
      deleteBtn.onclick = () => {
        closeComposer();
        openConfirm({
          confirmTitle: "Delete reminder?",
          confirmBody: `“${data.title}” will be removed for good.`,
          action: `/reminders/delete/${data.id}`,
        });
      };
    } else {
      reminderForm.action = "/reminders/create";
      // Default the date field to today for a brand new reminder.
      const today = new Date().toISOString().slice(0, 10);
      document.getElementById("reminderDate").value = today;
    }

    openComposer();
  }

  // Triggers that open a blank "new note" composer.
  [
    "quickNoteTrigger",
    "newNoteBtn",
    "emptyNoteTrigger",
    "emptyNoteTriggerPage",
  ].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("click", () => showNoteForm("create"));
  });

  // Triggers that open a blank "new reminder" composer.
  ["newReminderBtn", "emptyReminderTrigger"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("click", () => showReminderForm("create"));
  });

  // The floating "+" button opens whichever makes sense — default to a note,
  // since that's the most common quick action.
  const fab = document.getElementById("fabButton");
  if (fab) fab.addEventListener("click", () => showNoteForm("create"));

  // Edit buttons on note cards.
  document.querySelectorAll(".note-edit").forEach((btn) => {
    btn.addEventListener("click", () => {
      showNoteForm("edit", {
        id: btn.dataset.id,
        title: btn.dataset.title,
        content: btn.dataset.content,
        important: btn.dataset.important,
        reminderDate: btn.dataset.reminderDate,
        reminderTime: btn.dataset.reminderTime,
      });
    });
  });

  // Edit buttons on reminder items.
  document.querySelectorAll(".reminder-edit").forEach((btn) => {
    btn.addEventListener("click", () => {
      showReminderForm("edit", {
        id: btn.dataset.id,
        title: btn.dataset.title,
        description: btn.dataset.description,
        date: btn.dataset.date,
        time: btn.dataset.time,
        important: btn.dataset.important,
      });
    });
  });

  closeBtn.addEventListener("click", closeComposer);
  noteCancelBtn.addEventListener("click", closeComposer);
  reminderCancelBtn.addEventListener("click", closeComposer);

  // Click on the dimmed background (not the panel itself) also closes it.
  scrim.addEventListener("click", (e) => {
    if (e.target === scrim) closeComposer();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && scrim.classList.contains("is-open")) closeComposer();
  });
}

/* ---------------------------------------------------------------------- */
/* CONFIRM DIALOG (used before every delete)                              */
/* ---------------------------------------------------------------------- */

function openConfirm({ confirmTitle, confirmBody, action }) {
  const scrim = document.getElementById("confirmScrim");
  document.getElementById("confirmTitle").textContent = confirmTitle;
  document.getElementById("confirmBody").textContent = confirmBody;
  document.getElementById("confirmForm").action = action;
  scrim.classList.add("is-open");
}

function closeConfirm() {
  document.getElementById("confirmScrim").classList.remove("is-open");
}

function initConfirmDialog() {
  const scrim = document.getElementById("confirmScrim");
  const cancelBtn = document.getElementById("confirmCancel");

  document.querySelectorAll("[data-confirm-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      openConfirm({
        confirmTitle: btn.dataset.confirmTitle,
        confirmBody: btn.dataset.confirmBody,
        action: btn.dataset.confirmAction,
      });
    });
  });

  cancelBtn.addEventListener("click", closeConfirm);
  scrim.addEventListener("click", (e) => {
    if (e.target === scrim) closeConfirm();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && scrim.classList.contains("is-open")) closeConfirm();
  });
}

/* ---------------------------------------------------------------------- */
/* REMINDER CHECKBOX — play the completion animation, then submit         */
/* ---------------------------------------------------------------------- */

function initReminderCheckboxes() {
  document.querySelectorAll(".reminder-checkbox-form").forEach((form) => {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const item = form.closest(".reminder-item");
      item.classList.toggle("is-complete");

      // Let the toggle transition play (strikethrough, muted text, filled
      // circle) before the page reloads with the server's fresh state —
      // this is what makes the checkbox feel alive instead of instant.
      setTimeout(() => form.submit(), 260);
    });
  });
}

/* ---------------------------------------------------------------------- */
/* ENTRANCE ANIMATIONS — cards slide/fade in when scrolled into view      */
/* ---------------------------------------------------------------------- */

function initEntranceAnimations() {
  // Respect users who prefer reduced motion.
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const animTargets = document.querySelectorAll(
    ".note-card, .stat-card, .reminder-item, .quick-note, .section-block, .hero"
  );

  animTargets.forEach((el) => {
    el.style.opacity = "0";
    el.style.transform = "translateY(24px)";
  });

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry, i) => {
        if (entry.isIntersecting) {
          const el = entry.target;
          // Small stagger so elements don't all pop in at once.
          const delay = Array.from(animTargets).indexOf(el) * 60;
          setTimeout(() => {
            el.style.transition = "opacity 0.5s cubic-bezier(.4,0,.2,1), transform 0.5s cubic-bezier(.4,0,.2,1)";
            el.style.opacity = "1";
            el.style.transform = "translateY(0)";
          }, Math.min(delay, 400));
          observer.unobserve(el);
        }
      });
    },
    { threshold: 0.1 }
  );

  animTargets.forEach((el) => observer.observe(el));
}

/* ---------------------------------------------------------------------- */
/* CURSOR GLOW — subtle radial glow that follows the mouse                */
/* ---------------------------------------------------------------------- */

function initCursorGlow() {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  // Only on desktop — touch devices don't have a persistent cursor.
  if ("ontouchstart" in window) return;

  const glow = document.createElement("div");
  glow.className = "cursor-glow";
  document.body.appendChild(glow);

  let mouseX = -200, mouseY = -200;
  let curX = -200, curY = -200;

  document.addEventListener("mousemove", (e) => {
    mouseX = e.clientX;
    mouseY = e.clientY;
  });

  function animate() {
    curX += (mouseX - curX) * 0.15;
    curY += (mouseY - curY) * 0.15;
    glow.style.transform = `translate(${curX - 150}px, ${curY - 150}px)`;
    requestAnimationFrame(animate);
  }
  animate();
}

/* ---------------------------------------------------------------------- */
/* FAB SPARKLES — burst of sparkle particles on FAB click                 */
/* ---------------------------------------------------------------------- */

function initFabSparkles() {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const fab = document.getElementById("fabButton");
  if (!fab) return;

  fab.addEventListener("click", () => {
    const rect = fab.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;

    for (let i = 0; i < 12; i++) {
      createSparkle(cx, cy);
    }
  });

  function createSparkle(x, y) {
    const el = document.createElement("div");
    el.className = "sparkle";

    const angle = Math.random() * Math.PI * 2;
    const distance = 40 + Math.random() * 60;
    const size = 4 + Math.random() * 6;

    el.style.cssText = `
      position: fixed;
      left: ${x}px;
      top: ${y}px;
      width: ${size}px;
      height: ${size}px;
      border-radius: 50%;
      pointer-events: none;
      z-index: 100;
      background: ${["#7C3AED", "#EC4899", "#F97316", "#8B5CF6", "#F472B6"][Math.floor(Math.random() * 5)]};
      box-shadow: 0 0 6px currentColor;
    `;
    document.body.appendChild(el);

    const dx = Math.cos(angle) * distance;
    const dy = Math.sin(angle) * distance;

    el.animate(
      [
        { transform: "translate(0, 0) scale(1)", opacity: 1 },
        { transform: `translate(${dx}px, ${dy}px) scale(0)`, opacity: 0 },
      ],
      { duration: 600 + Math.random() * 300, easing: "cubic-bezier(.4,0,.2,1)", fill: "forwards" }
    ).onfinish = () => el.remove();
  }
}

