(() => {
    const dialog = document.getElementById("provider-sign-in");
    if (!dialog || typeof dialog.showModal !== "function") return;

    const title = document.getElementById("provider-dialog-title");
    const fallback = document.getElementById("provider-dialog-fallback");
    let trigger;

    dialog.addEventListener("close", () => trigger?.focus());
    document.querySelectorAll(".provider-card[data-provider]").forEach((link) => {
        link.addEventListener("click", (event) => {
            if (event.defaultPrevented || event.button !== 0 ||
                event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

            event.preventDefault();
            trigger = link;
            title.textContent = `Sign in to ${link.dataset.provider}`;
            fallback.href = link.href;
            fallback.textContent = `Open ${link.dataset.provider} in a new tab ↗`;
            dialog.showModal();

            const width = Math.min(460, screen.availWidth);
            const height = Math.min(680, screen.availHeight);
            const left = Math.max(0, Math.round(window.screenX + (window.outerWidth - width) / 2));
            const top = Math.max(0, Math.round(window.screenY + (window.outerHeight - height) / 2));
            window.open(link.href, "_blank", `popup,noopener,noreferrer,width=${width},height=${height},left=${left},top=${top}`);
        });
    });
})();
