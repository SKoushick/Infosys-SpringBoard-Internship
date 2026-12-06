// TEDMind Client-side Interactivity

document.addEventListener("DOMContentLoaded", function () {
  // 1. Interactive Tag Selection Pills in Recommendation Form (skip if studio inline manager handles them)
  const tagPills = document.querySelectorAll(".interest-tag-pill");
  const hiddenInterestInput = document.getElementById("selectedInterestsInput");

  if (tagPills.length > 0 && !(hiddenInterestInput && hiddenInterestInput.dataset.studioManaged === "1")) {
    tagPills.forEach((pill) => {
      pill.addEventListener("click", function () {
        this.classList.toggle("selected");
        this.classList.toggle("btn-outline-secondary");
        this.classList.toggle("btn-ted");

        const selected = Array.from(
          document.querySelectorAll(".interest-tag-pill.selected")
        ).map((p) => p.dataset.tag);

        if (hiddenInterestInput) {
          hiddenInterestInput.value = selected.join(",");
        }
      });
    });
  }

  // 2. Real-time Talk Autocomplete Search (skip if studio inline manager handles it)
  const talkSearchInput = document.getElementById("talkSearchInput");
  const talkResultsList = document.getElementById("talkSearchResults");
  const seedTalkIdInput = document.getElementById("seedTalkIdInput");
  const selectedTalkDisplay = document.getElementById("selectedTalkDisplay");

  if (talkSearchInput && talkResultsList && talkSearchInput.dataset.studioManaged !== "1") {
    let debounceTimer;

    talkSearchInput.addEventListener("input", function () {
      clearTimeout(debounceTimer);
      const query = this.value.trim();

      if (query.length < 2) {
        talkResultsList.innerHTML = "";
        talkResultsList.classList.add("d-none");
        return;
      }

      debounceTimer = setTimeout(() => {
        fetch(`/recommendations/api/search-titles/?q=${encodeURIComponent(query)}`)
          .then((res) => res.json())
          .then((data) => {
            talkResultsList.innerHTML = "";
            if (data.results && data.results.length > 0) {
              data.results.forEach((talk) => {
                const item = document.createElement("a");
                item.href = "#";
                item.className = "list-group-item list-group-item-action py-2";
                item.innerHTML = `
                  <div class="d-flex w-100 justify-content-between align-items-center">
                    <strong class="text-dark">${escapeHtml(talk.title)}</strong>
                    <small class="text-muted"><i class="bi bi-eye"></i> ${talk.views}</small>
                  </div>
                  <small class="text-muted">${escapeHtml(talk.speaker)}</small>
                `;
                item.addEventListener("click", function (e) {
                  e.preventDefault();
                  seedTalkIdInput.value = talk.id;
                  selectedTalkDisplay.classList.remove("d-none");
                  selectedTalkDisplay.innerHTML = `
                    <div class="alert alert-success d-flex justify-content-between align-items-center py-2 px-3 mb-0">
                      <div>
                        <strong>Selected Seed Talk:</strong> ${escapeHtml(talk.title)}
                        <span class="text-muted">(${escapeHtml(talk.speaker)})</span>
                      </div>
                      <button type="button" class="btn btn-sm btn-outline-danger" id="clearSeedTalkBtn">Change</button>
                    </div>
                  `;
                  talkResultsList.classList.add("d-none");
                  talkSearchInput.value = "";

                  document.getElementById("clearSeedTalkBtn").addEventListener("click", function () {
                    seedTalkIdInput.value = "";
                    selectedTalkDisplay.innerHTML = "";
                    selectedTalkDisplay.classList.add("d-none");
                  });
                });
                talkResultsList.appendChild(item);
              });
              talkResultsList.classList.remove("d-none");
            } else {
              talkResultsList.innerHTML = `
                <div class="list-group-item text-muted py-2">No talks found matching "${escapeHtml(query)}"</div>
              `;
              talkResultsList.classList.remove("d-none");
            }
          })
          .catch((err) => console.error("Search error:", err));
      }, 250);
    });

    document.addEventListener("click", function (e) {
      if (!talkSearchInput.contains(e.target) && !talkResultsList.contains(e.target)) {
        talkResultsList.classList.add("d-none");
      }
    });
  }

  // 3. AJAX Save / Bookmark Talk buttons (CSRF-protected POST; syncs desktop & mobile badges)
  const getCsrfToken = () => {
    const tokenInput = document.querySelector("[name=csrfmiddlewaretoken]");
    if (tokenInput && tokenInput.value) return tokenInput.value;
    if (document.cookie && document.cookie !== "") {
      const cookies = document.cookie.split(";");
      for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.startsWith("csrftoken=")) {
          return decodeURIComponent(cookie.substring("csrftoken=".length));
        }
      }
    }
    return "";
  };

  const saveButtons = document.querySelectorAll(".btn-save-talk");
  saveButtons.forEach((btn) => {
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      const parentForm = this.closest("form");
      const url = this.dataset.url || (parentForm && parentForm.getAttribute("action")) || this.getAttribute("href");
      if (!url) return;
      const icon = this.querySelector("i");
      const textSpan = this.querySelector(".btn-save-text");

      fetch(url, {
        method: "POST",
        headers: {
          "X-Requested-With": "XMLHttpRequest",
          "X-CSRFToken": getCsrfToken(),
        },
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.status === "ok") {
            if (data.action === "added") {
              if (icon) {
                icon.className = "bi bi-bookmark-fill text-danger me-1";
              }
              if (textSpan) textSpan.innerText = "Saved";
              this.classList.add("btn-saved");
            } else {
              if (icon) {
                icon.className = "bi bi-bookmark me-1";
              }
              if (textSpan) textSpan.innerText = "Save";
              this.classList.remove("btn-saved");
            }

            const badges = document.querySelectorAll(".saved-talks-nav-badge");
            badges.forEach((badge) => {
              let cur = parseInt(badge.innerText, 10) || 0;
              cur = data.action === "added" ? cur + 1 : Math.max(0, cur - 1);
              badge.innerText = cur;
              badge.style.display = cur > 0 ? "inline-block" : "none";
            });
          }
        })
        .catch((err) => console.error("Save error:", err));
    });
  });

  // 4. Architecture selectable box active state sync (fallback for browsers without :has)
  const radioBoxes = document.querySelectorAll('.selectable-box input[type="radio"]');
  if (radioBoxes.length > 0) {
    const syncSelectedBoxes = () => {
      radioBoxes.forEach((radio) => {
        const box = radio.closest(".selectable-box");
        if (box) {
          box.classList.toggle("is-selected", radio.checked);
        }
      });
    };
    radioBoxes.forEach((radio) => {
      radio.addEventListener("change", syncSelectedBoxes);
    });
    syncSelectedBoxes();
  }

  // 5. Auto-dismiss alerts after 4 seconds
  const alerts = document.querySelectorAll(".alert-dismissible");
  alerts.forEach((alert) => {
    setTimeout(() => {
      try {
        const bsAlert = new bootstrap.Alert(alert);
        bsAlert.close();
      } catch (e) {}
    }, 4000);
  });

  // 5b. Light / Dark Theme Toggle (single control, persists preference in localStorage)
  const syncThemeUi = (theme) => {
    const isDark = theme === "dark";
    document.documentElement.setAttribute("data-theme", theme);
    document.querySelectorAll(".btn-theme-toggle").forEach((btn) => {
      btn.setAttribute("aria-pressed", isDark ? "true" : "false");
      btn.setAttribute("title", isDark ? "Switch to Light Mode" : "Switch to Dark Mode");
      btn.setAttribute("aria-label", isDark ? "Switch to Light Mode" : "Switch to Dark Mode");
      const icon = btn.querySelector(".theme-toggle-icon");
      const label = btn.querySelector(".theme-toggle-label");
      if (icon) {
        icon.className = isDark
          ? "bi bi-sun-fill text-warning theme-toggle-icon"
          : "bi bi-moon-stars theme-toggle-icon";
      }
      if (label) {
        label.textContent = isDark ? "Light Mode" : "Dark Mode";
      }
    });
  };

  const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
  syncThemeUi(currentTheme);

  document.querySelectorAll(".btn-theme-toggle").forEach((btn) => {
    btn.addEventListener("click", function () {
      const active = document.documentElement.getAttribute("data-theme") || "light";
      const nextTheme = active === "dark" ? "light" : "dark";
      try {
        localStorage.setItem("tedmind-theme", nextTheme);
      } catch (e) {}
      syncThemeUi(nextTheme);
    });
  });

  // 5c. Desktop Sidebar Expand / Collapse Controller with Collapsed Icon Tooltips
  const sidebarToggleBtn = document.getElementById("sidebarCollapseToggle");
  const desktopSidebar = document.getElementById("desktopSidebar");
  const sidebarTooltips = [];

  if (desktopSidebar && typeof bootstrap !== "undefined" && bootstrap.Tooltip) {
    desktopSidebar.querySelectorAll("[data-tm-tooltip]").forEach((el) => {
      const tipText = el.getAttribute("data-tm-tooltip") || "";
      if (!tipText) return;
      el.setAttribute("data-bs-toggle", "tooltip");
      el.setAttribute("data-bs-placement", "right");
      el.setAttribute("data-bs-title", tipText);
      const instance = new bootstrap.Tooltip(el, {
        trigger: "hover focus",
        container: "body",
      });
      sidebarTooltips.push(instance);
      el.addEventListener("click", () => instance.hide());
    });
  }

  const syncSidebarUi = (collapsed) => {
    if (collapsed) {
      document.documentElement.setAttribute("data-sidebar-collapsed", "true");
    } else {
      document.documentElement.removeAttribute("data-sidebar-collapsed");
    }

    if (sidebarToggleBtn) {
      sidebarToggleBtn.setAttribute("aria-expanded", collapsed ? "false" : "true");
      const toggleLabel = collapsed ? "Expand sidebar" : "Collapse sidebar";
      sidebarToggleBtn.setAttribute("title", toggleLabel);
      sidebarToggleBtn.setAttribute("aria-label", toggleLabel);
      const icon = sidebarToggleBtn.querySelector("i");
      if (icon) {
        icon.className = collapsed ? "bi bi-layout-sidebar" : "bi bi-layout-sidebar-inset";
      }
    }

    sidebarTooltips.forEach((tip) => {
      tip.hide();
      if (collapsed) {
        tip.enable();
      } else {
        tip.disable();
      }
    });
  };

  syncSidebarUi(document.documentElement.getAttribute("data-sidebar-collapsed") === "true");

  if (sidebarToggleBtn) {
    sidebarToggleBtn.addEventListener("click", function () {
      const isCollapsed = document.documentElement.getAttribute("data-sidebar-collapsed") === "true";
      const nextCollapsed = !isCollapsed;
      try {
        localStorage.setItem("tedmind-sidebar-collapsed", nextCollapsed ? "true" : "false");
      } catch (e) {}
      syncSidebarUi(nextCollapsed);
    });
  }

  // 6. Lazy-hydrate TED talk thumbnails and embed URLs via /api/talks/media/
  hydrateTalkThumbnails();

  // 7. Wire In-App TED Video Player buttons & cleanup on modal close
  document.addEventListener("click", function (e) {
    const playBtn = e.target.closest(".btn-play-talk");
    if (!playBtn) return;
    e.preventDefault();
    openTedPlayer({
      talkId: playBtn.dataset.talkId,
      title: playBtn.dataset.talkTitle || "TED Talk",
      speaker: playBtn.dataset.talkSpeaker || "",
      embedUrl: playBtn.dataset.embedUrl || "",
      externalUrl: playBtn.dataset.talkUrl || "",
      detailUrl: playBtn.dataset.detailUrl || (playBtn.dataset.talkId ? `/talks/${playBtn.dataset.talkId}/` : "#"),
    });
  });

  const playerModalEl = document.getElementById("tedPlayerModal");
  if (playerModalEl) {
    playerModalEl.addEventListener("hidden.bs.modal", function () {
      const iframe = document.getElementById("tedModalIframe");
      if (iframe) iframe.src = "";
    });
  }
});

function applyTalkMediaToDom(talkId, media) {
  if (!media) return;
  if (media.thumbnail_url) {
    document.querySelectorAll(`img[data-talk-thumb-id="${talkId}"]`).forEach((img) => {
      img.src = media.thumbnail_url;
      img.classList.remove("d-none");
    });
  }
  if (media.embed_url) {
    document.querySelectorAll(`.btn-play-talk[data-talk-id="${talkId}"]`).forEach((btn) => {
      btn.dataset.embedUrl = media.embed_url;
    });
    const inlineIframe = document.getElementById("tedDetailEmbedIframe");
    if (inlineIframe && inlineIframe.dataset.talkId === String(talkId) && !inlineIframe.dataset.canonicalLoaded) {
      inlineIframe.dataset.canonicalLoaded = "1";
      inlineIframe.dataset.embedUrl = media.embed_url;
      if (inlineIframe.getAttribute("src") && inlineIframe.getAttribute("src") !== media.embed_url) {
        inlineIframe.src = media.embed_url;
      }
    }
  }
}

function hydrateTalkThumbnails() {
  const missingImgs = Array.from(document.querySelectorAll("img[data-talk-thumb-id].d-none"));
  if (missingImgs.length === 0) return;

  const uniqueIds = Array.from(
    new Set(missingImgs.map((img) => img.dataset.talkThumbId).filter(Boolean))
  );
  const chunkSize = 12;

  for (let i = 0; i < uniqueIds.length; i += chunkSize) {
    const batch = uniqueIds.slice(i, i + chunkSize);
    fetch(`/api/talks/media/?ids=${encodeURIComponent(batch.join(","))}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!data || !data.media) return;
        Object.entries(data.media).forEach(([tid, media]) => {
          applyTalkMediaToDom(tid, media);
        });
      })
      .catch((err) => console.debug("Media hydration skipped:", err));
  }
}

function openTedPlayer({ talkId, title, speaker, embedUrl, externalUrl, detailUrl }) {
  const modalEl = document.getElementById("tedPlayerModal");
  const titleEl = document.getElementById("tedPlayerModalLabel");
  const speakerEl = document.getElementById("tedPlayerSpeaker");
  const iframeEl = document.getElementById("tedModalIframe");
  const loadingEl = document.getElementById("tedPlayerLoading");
  const detailLink = document.getElementById("tedModalDetailLink");
  const extLink = document.getElementById("tedModalExternalLink");

  if (!modalEl || !iframeEl) return;

  if (titleEl) titleEl.textContent = title;
  if (speakerEl) speakerEl.textContent = speaker;
  if (detailLink) detailLink.href = detailUrl || "#";
  if (extLink) {
    extLink.href = externalUrl || "#";
    extLink.classList.toggle("d-none", !externalUrl);
  }

  const bsModal = bootstrap.Modal.getOrCreateInstance(modalEl);
  bsModal.show();

  if (loadingEl) loadingEl.classList.remove("d-none");
  iframeEl.onload = () => {
    if (loadingEl) loadingEl.classList.add("d-none");
  };

  if (talkId) {
    fetch(`/api/talks/media/?ids=${encodeURIComponent(talkId)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        const resolved = data && data.media && data.media[String(talkId)];
        if (resolved) {
          applyTalkMediaToDom(talkId, resolved);
          iframeEl.src = resolved.embed_url || embedUrl || "";
        } else {
          iframeEl.src = embedUrl || "";
        }
      })
      .catch(() => {
        iframeEl.src = embedUrl || "";
      });
  } else {
    iframeEl.src = embedUrl || "";
  }
}

function escapeHtml(text) {
  const map = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;",
  };
  return String(text || "").replace(/[&<>"']/g, function (m) {
    return map[m];
  });
}
