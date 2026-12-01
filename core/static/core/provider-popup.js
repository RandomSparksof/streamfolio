(() => {
    const dialog = document.getElementById("provider-sign-in");
    if (!dialog || typeof dialog.showModal !== "function") return;

    const title = document.getElementById("provider-dialog-title");
    const fallback = document.getElementById("provider-dialog-fallback");
    const status = document.getElementById("provider-dialog-status");
    const continueButton = document.getElementById("provider-dialog-continue");
    const importButton = document.getElementById("provider-dialog-import");
    const dismiss = document.getElementById("provider-dialog-dismiss");
    let trigger;

    continueButton.addEventListener("click", () => {
        title.textContent = `Import from ${trigger.dataset.provider}?`;
        status.textContent = "Choose Start import to request viewing history for the profile you selected.";
        continueButton.hidden = true;
        fallback.hidden = true;
        importButton.hidden = false;
        dismiss.textContent = "Not now";
        importButton.focus();
    });

    importButton.addEventListener("click", () => {
        title.textContent = "Import unavailable";
        status.textContent = `${trigger.dataset.provider} has no verified history transfer to StreamFolio. No records were imported.`;
        importButton.hidden = true;
        dismiss.textContent = "Back to StreamFolio";
        dismiss.focus();
    });

    dialog.addEventListener("close", () => trigger?.focus());
    document.querySelectorAll(".provider-card[data-provider]").forEach((link) => {
        link.addEventListener("click", (event) => {
            if (event.defaultPrevented || event.button !== 0 ||
                event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

            event.preventDefault();
            trigger = link;
            title.textContent = `Sign in to ${link.dataset.provider}`;
            status.textContent = "Sign in on the provider’s site and select your profile. Return here when you’re done.";
            continueButton.hidden = false;
            importButton.hidden = true;
            fallback.hidden = false;
            dismiss.textContent = "Back to StreamFolio";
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
