/**
 * AI Inventory Engine - Unified Controller (V4 - Redesign)
 */
console.log("IntelliStock Engine Loading...");

const API_BASE = "";
let TOKEN = localStorage.getItem("inventory_token");
let CURRENT_USER = JSON.parse(localStorage.getItem("inventory_user"));
let CURRENT_INDUSTRY = "";
let transactionChartInstance = null;
let warehouseChartInstance = null;
let ACTIVE_PILL_INDUSTRY = null;
let isExpiryBannerDismissed = false;

// ─── Core Initialization ───────────────────────────────────
window.addEventListener("DOMContentLoaded", () => {
    console.log("IntelliStock: DOM Ready");

    // 1. Setup Login Form
    const loginForm = document.getElementById("login-form");
    if (loginForm) {
        loginForm.onsubmit = handleLogin;
    }

    // Signup Form setup
    const signupForm = document.getElementById("signup-form");
    if (signupForm) {
        signupForm.onsubmit = handleSignup;
    }

    // Toggle forms
    const goToSignup = document.getElementById("go-to-signup");
    if (goToSignup) {
        goToSignup.onclick = (e) => {
            e.preventDefault();
            toggleAuthSection("signup");
        };
    }

    const goToSignin = document.getElementById("go-to-signin");
    if (goToSignin) {
        goToSignin.onclick = (e) => {
            e.preventDefault();
            toggleAuthSection("signin");
        };
    }

    // Populate signup industry and dynamic role options
    let signupIndustriesData = [];
    const signupIndustrySelect = document.getElementById("signup-industry");
    const signupRoleSelect = document.getElementById("signup-role");
    if (signupIndustrySelect && signupRoleSelect) {
        // Clear static roles initially, dynamic updates will fill them
        signupRoleSelect.innerHTML = '<option value="">Select Industry First</option>';

        fetch("/industries")
            .then(res => res.json())
            .then(industries => {
                if (industries) {
                    signupIndustriesData = industries;
                    industries.forEach(ind => {
                        const opt = document.createElement("option");
                        opt.value = ind.name;
                        opt.textContent = ind.display_name || (ind.name.charAt(0).toUpperCase() + ind.name.slice(1));
                        signupIndustrySelect.appendChild(opt);
                    });
                }
            })
            .catch(err => console.error("Error loading signup industries:", err));

        signupIndustrySelect.onchange = (e) => {
            const selectedIndName = e.target.value;
            signupRoleSelect.innerHTML = '<option value="">Select Role</option>';
            if (!selectedIndName) {
                signupRoleSelect.innerHTML = '<option value="">Select Industry First</option>';
                return;
            }

            const ind = signupIndustriesData.find(i => i.name === selectedIndName);
            
            // 1. First, always add the standard baseline system roles the user requested
            const defaults = [
                { value: "store_clerk", text: "Store Clerk (View + Sell)" },
                { value: "warehouse_staff", text: "Warehouse Staff (Move + Pack)" },
                { value: "pharmacist", text: "Pharmacist (Dispense only)" },
                { value: "admin", text: "Admin (Configure rules)" }
            ];
            
            let addedRoles = new Set();
            defaults.forEach(d => {
                const opt = document.createElement("option");
                opt.value = d.value;
                opt.textContent = d.text;
                signupRoleSelect.appendChild(opt);
                addedRoles.add(d.value);
            });

            // 2. Next, dynamically append any extra custom roles this industry profile has
            if (ind && ind.role_labels && Object.keys(ind.role_labels).length > 0) {
                Object.entries(ind.role_labels).forEach(([roleKey, roleLabel]) => {
                    let mappedValue = roleKey;
                    if (roleKey === "staff") {
                        if (ind.name === "retail") mappedValue = "store_clerk";
                        else if (ind.name === "healthcare") mappedValue = "pharmacist";
                        else if (ind.name === "logistics" || ind.name === "warehouse") mappedValue = "warehouse_staff";
                    } else if (roleKey === "manager") mappedValue = "manager";
                    else if (roleKey === "admin") mappedValue = "admin";

                    // Prevent duplicating standard roles we already added
                    if (!addedRoles.has(mappedValue)) {
                        const opt = document.createElement("option");
                        opt.value = mappedValue;
                        opt.textContent = roleLabel;
                        signupRoleSelect.appendChild(opt);
                        addedRoles.add(mappedValue);
                    }
                });
            }
        };
    }

    // Forgot Password toggle
    const goToForgot = document.getElementById("go-to-forgot");
    if (goToForgot) {
        goToForgot.onclick = (e) => {
            e.preventDefault();
            toggleAuthSection("forgot");
        };
    }

    const backToLogin = document.getElementById("back-to-login");
    if (backToLogin) {
        backToLogin.onclick = (e) => {
            e.preventDefault();
            toggleAuthSection("signin");
        };
    }

    // Verify Identity button (forgot password step 1)
    const btnVerify = document.getElementById("btn-verify-identity");
    if (btnVerify) {
        btnVerify.onclick = (e) => {
            e.preventDefault();
            verifyForgotPasswordCredentials();
        };
    }

    // Forgot Password Form submit (forgot password step 2)
    const forgotForm = document.getElementById("forgot-password-form");
    if (forgotForm) {
        forgotForm.onsubmit = handleForgotPassword;
    }

    // Change Password Modal inside Dashboard
    const btnChangePasswordTrigger = document.getElementById("btn-change-password-trigger");
    if (btnChangePasswordTrigger) {
        btnChangePasswordTrigger.onclick = showChangePasswordModal;
    }


    // 2. Setup Global Click Handler (for Sidebar & Buttons)
    document.onclick = handleGlobalClicks;

    // 3. Setup Industry Switcher
    const trigger = document.getElementById("industry-dropdown-trigger");
    if (trigger) {
        trigger.onclick = (e) => {
            e.stopPropagation();
            document.getElementById("industry-dropdown-menu").classList.toggle("active");
        };
    }

    // 3b. Setup Global Search Bar
    const searchInput = document.getElementById("global-search-input");
    if (searchInput) {
        searchInput.oninput = handleGlobalSearch;
    }

    // Notifications Button Click Handler
    const notifBtn = document.querySelector(".notification-btn");
    if (notifBtn) {
        notifBtn.onclick = async () => {
            const lowStockItems = await apiFetch(`/reports/low-stock`);
            const expiringItems = await apiFetch(`/reports/expiring-soon`);

            let filteredLowStock = lowStockItems || [];
            let filteredExpiring = expiringItems || [];
            if (CURRENT_INDUSTRY) {
                filteredLowStock = filteredLowStock.filter(i => i.industry_name === CURRENT_INDUSTRY);
                filteredExpiring = filteredExpiring.filter(i => i.industry_name === CURRENT_INDUSTRY);
            }

            document.getElementById("modal-container").classList.add("active");
            const container = document.getElementById("modal-content");
            
            let html = `<h2>System Alerts & Notifications</h2>`;
            if (filteredLowStock.length === 0 && filteredExpiring.length === 0) {
                html += `<p class="label-meta" style="text-align:center; padding: 24px;">No new alerts. All systems operational!</p>`;
            } else {
                html += `<div style="display:flex; flex-direction:column; gap:12px; margin-top:16px; max-height: 350px; overflow-y: auto;">`;
                filteredLowStock.forEach(item => {
                    html += `
                        <div class="alert-item" style="border: 1px solid var(--border-default); border-radius: 8px; background: #fff5f5; padding: 12px;">
                            <div style="display:flex; gap:10px; align-items:center;">
                                <div class="alert-dot red" style="margin-top:0;"></div>
                                <div>
                                    <div class="alert-text" style="margin-bottom:0; font-size:12px;"><strong>Low Stock:</strong> <strong>${item.sku}</strong> (${item.name}) has dropped below critical reorder threshold. Stock level is <strong>${item.quantity}</strong>.</div>
                                </div>
                            </div>
                        </div>
                    `;
                });
                filteredExpiring.forEach(item => {
                    const expiryDate = getExpiryFromAttrs(item.attributes) || "N/A";
                    html += `
                        <div class="alert-item" style="border: 1px solid var(--border-default); border-radius: 8px; background: #fffbeb; padding: 12px;">
                            <div style="display:flex; gap:10px; align-items:center;">
                                <div class="alert-dot amber" style="margin-top:0;"></div>
                                <div>
                                    <div class="alert-text" style="margin-bottom:0; font-size:12px;"><strong>Expiring Soon:</strong> <strong>${item.sku}</strong> (${item.name}) is nearing expiration (Expiry: ${expiryDate}).</div>
                                </div>
                            </div>
                        </div>
                    `;
                });
                html += `</div>`;
            }
            container.innerHTML = html;
        };
    }

    // Refresh Button Click Handler
    const refreshBtn = document.getElementById("refresh-btn");
    if (refreshBtn) {
        refreshBtn.onclick = () => {
            const activeView = document.querySelector(".view.active").id.replace("view-", "");
            switchView(activeView);
            showNotification("Refreshed inventory dashboard data.", "success");
        };
    }

    // Auto-refresh Toggle Handler
    let autoRefreshInterval = null;
    const autoToggle = document.getElementById("auto-refresh-toggle");
    if (autoToggle) {
        // Start by default for real-time
        autoToggle.checked = true;
        autoRefreshInterval = setInterval(() => {
            const mainScreenActive = document.getElementById("main-screen") && document.getElementById("main-screen").classList.contains("active");
            const overviewActive = document.getElementById("view-overview") && document.getElementById("view-overview").classList.contains("active");
            if (TOKEN && mainScreenActive && overviewActive) {
                loadDashboard();
            }
        }, 5000);

        autoToggle.onchange = () => {
            if (autoToggle.checked) {
                autoRefreshInterval = setInterval(() => {
                    const mainScreenActive = document.getElementById("main-screen") && document.getElementById("main-screen").classList.contains("active");
                    const overviewActive = document.getElementById("view-overview") && document.getElementById("view-overview").classList.contains("active");
                    if (TOKEN && mainScreenActive && overviewActive) {
                        loadDashboard();
                    }
                }, 5000);
            } else {
                if (autoRefreshInterval) {
                    clearInterval(autoRefreshInterval);
                    autoRefreshInterval = null;
                }
            }
        };
    }

    // 4. Check Auth State
    if (TOKEN && CURRENT_USER) {
        apiFetch("/auth/me").then(user => {
            if (!user) return;

            if (user.role !== "admin" && user.industry_name) {
                CURRENT_INDUSTRY = user.industry_name;
                const container = document.querySelector(".custom-dropdown-container");
                if (container) container.style.display = "none";
            }

            showScreen("main-screen");
            updateUserUI();
            loadIndustries().then(() => loadDashboard());
        });
    } else {
        showScreen("login-screen");
    }
});

function showNotification(message, type = "info") {
    let container = document.getElementById("toast-container");
    if (!container) {
        container = document.createElement("div");
        container.id = "toast-container";
        container.style.position = "fixed";
        container.style.bottom = "20px";
        container.style.right = "20px";
        container.style.zIndex = "9999";
        container.style.display = "flex";
        container.style.flexDirection = "column";
        container.style.gap = "10px";
        document.body.appendChild(container);
    }

    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.style.background = type === "success" ? "var(--success-bg)" : type === "error" ? "var(--danger-bg)" : "var(--primary-light)";
    toast.style.color = type === "success" ? "var(--success-text)" : type === "error" ? "var(--danger-text)" : "var(--primary-dark)";
    toast.style.padding = "12px 18px";
    toast.style.borderRadius = "8px";
    toast.style.boxShadow = "0 4px 12px rgba(0,0,0,0.15)";
    toast.style.fontSize = "13px";
    toast.style.fontWeight = "500";
    toast.style.display = "flex";
    toast.style.alignItems = "center";
    toast.style.gap = "8px";
    toast.style.animation = "slideUp 0.3s ease-out";
    
    let icon = "ti ti-info-circle";
    if (type === "success") icon = "ti ti-circle-check";
    if (type === "error") icon = "ti ti-alert-triangle";

    toast.innerHTML = `<i class="${icon}" style="font-size:16px;"></i> <span>${message}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = "0";
        toast.style.transform = "translateY(20px)";
        toast.style.transition = "opacity 0.3s, transform 0.3s";
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ─── Event Handlers ────────────────────────────────────────
function handleGlobalClicks(e) {
    const target = e.target;

    // Sidebar Nav
    const navItem = target.closest(".nav-item");
    if (navItem) {
        e.preventDefault();
        const view = navItem.getAttribute("data-view");
        switchView(view);
        document.querySelectorAll(".nav-item").forEach(i => i.classList.remove("active"));
        navItem.classList.add("active");
        return;
    }

    // Logout
    if (target.closest("#logout-btn")) {
        handleLogout();
        return;
    }

    // Custom Dropdown Close
    if (!target.closest(".custom-dropdown-container")) {
        const menu = document.getElementById("industry-dropdown-menu");
        if (menu && menu.classList.contains("active")) {
            menu.classList.remove("active");
        }
    }

    // Modal Close
    if (target.closest(".modal-close") || target.classList.contains("modal-overlay")) {
        closeModal();
    }
}

async function handleLogin(e) {
    if (e) e.preventDefault();

    const usernameInput = document.getElementById("username");
    const passwordInput = document.getElementById("password");
    const errorEl = document.getElementById("login-error");

    if (!usernameInput || !passwordInput) return;

    try {
        const params = new URLSearchParams();
        params.append("username", usernameInput.value);
        params.append("password", passwordInput.value);

        const response = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: params
        });

        if (!response.ok) throw new Error("Invalid username or password.");

        const data = await response.json();
        TOKEN = data.access_token;
        CURRENT_USER = { username: data.username, role: data.role };

        localStorage.setItem("inventory_token", TOKEN);
        localStorage.setItem("inventory_user", JSON.stringify(CURRENT_USER));

        const user = await apiFetch("/auth/me");
        if (user && user.role !== "admin" && user.industry_name) {
            CURRENT_INDUSTRY = user.industry_name;
            const container = document.querySelector(".custom-dropdown-container");
            if (container) container.style.display = "none";
        }

        showScreen("main-screen");
        updateUserUI();
        await loadIndustries();
        loadDashboard();
    } catch (err) {
        if (errorEl) errorEl.textContent = err.message;
    }
}

function toggleAuthSection(mode) {
    const signin = document.getElementById("signin-section");
    const signup = document.getElementById("signup-section");
    const forgot = document.getElementById("forgot-password-section");
    const container = document.getElementById("auth-container");

    const loginError = document.getElementById("login-error");
    const signupError = document.getElementById("signup-error");
    const forgotError = document.getElementById("forgot-error");
    const forgotSuccess = document.getElementById("forgot-success");
    if (loginError) loginError.textContent = "";
    if (signupError) signupError.textContent = "";
    if (forgotError) forgotError.textContent = "";
    if (forgotSuccess) forgotSuccess.textContent = "";

    if (mode === "signup") {
        if (signin) signin.style.display = "none";
        if (forgot) forgot.style.display = "none";
        if (signup) signup.style.display = "block";
        if (container) container.style.maxWidth = "600px";
    } else if (mode === "forgot") {
        if (signin) signin.style.display = "none";
        if (signup) signup.style.display = "none";
        if (forgot) forgot.style.display = "block";
        if (container) container.style.maxWidth = "480px";

        // Reset 2-step forgot password wizard state
        const step1 = document.getElementById("forgot-step-1-fields");
        const step2 = document.getElementById("forgot-step-2-fields");
        const userInp = document.getElementById("forgot-username");
        const emailInp = document.getElementById("forgot-email");
        const newPassInp = document.getElementById("forgot-new-password");
        const confPassInp = document.getElementById("forgot-confirm-password");
        
        if (step1) step1.style.display = "block";
        if (step2) step2.style.display = "none";
        if (userInp) { userInp.disabled = false; userInp.value = ""; }
        if (emailInp) { emailInp.disabled = false; emailInp.value = ""; }
        if (newPassInp) { newPassInp.value = ""; newPassInp.required = false; }
        if (confPassInp) { confPassInp.value = ""; confPassInp.required = false; }
    } else {
        if (signup) signup.style.display = "none";
        if (forgot) forgot.style.display = "none";
        if (signin) signin.style.display = "block";
        if (container) container.style.maxWidth = "480px";
    }
}

async function handleSignup(e) {
    if (e) e.preventDefault();

    const fullname = document.getElementById("signup-fullname").value;
    const email = document.getElementById("signup-email").value;
    const username = document.getElementById("signup-username").value;
    const industry = document.getElementById("signup-industry").value;
    const role = document.getElementById("signup-role").value;
    const password = document.getElementById("signup-password").value;
    const confirmPassword = document.getElementById("signup-confirmpassword").value;
    const errorEl = document.getElementById("signup-error");

    if (password !== confirmPassword) {
        if (errorEl) errorEl.textContent = "Passwords do not match.";
        return;
    }

    try {
        const payload = {
            username: username,
            email: email,
            full_name: fullname,
            password: password,
            confirm_password: confirmPassword,
            role: role,
            industry_name: industry
        };

        const response = await fetch(`${API_BASE}/auth/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const err = await response.json();
            let errMsg = err.detail || "Failed to create account.";
            if (Array.isArray(err.detail)) {
                errMsg = err.detail.map(d => d.msg).join(", ");
            }
            throw new Error(errMsg);
        }

        alert("Account created successfully! Please sign in with your new credentials.");
        toggleAuthSection("signin");
        
        const usernameInput = document.getElementById("username");
        if (usernameInput) usernameInput.value = username;
    } catch (err) {
        if (errorEl) errorEl.textContent = err.message;
    }
}

async function verifyForgotPasswordCredentials() {
    const username = document.getElementById("forgot-username").value;
    const email = document.getElementById("forgot-email").value;
    
    const errorEl = document.getElementById("forgot-error");
    const successEl = document.getElementById("forgot-success");

    if (errorEl) errorEl.textContent = "";
    if (successEl) successEl.textContent = "";

    if (!username || !email) {
        if (errorEl) errorEl.textContent = "Please fill in both Username and Email Address.";
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/auth/verify-reset-credentials`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, email })
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || "Verification failed. Check your credentials.");
        }

        // Lock fields, display Step 2
        document.getElementById("forgot-username").disabled = true;
        document.getElementById("forgot-email").disabled = true;
        
        document.getElementById("forgot-step-1-fields").style.display = "none";
        
        const step2 = document.getElementById("forgot-step-2-fields");
        step2.style.display = "block";
        
        // Make the step 2 password fields required
        const newPassInp = document.getElementById("forgot-new-password");
        const confPassInp = document.getElementById("forgot-confirm-password");
        if (newPassInp) newPassInp.required = true;
        if (confPassInp) confPassInp.required = true;

        if (successEl) successEl.textContent = "Identity verified! Please set your new password.";
    } catch (err) {
        if (errorEl) errorEl.textContent = err.message;
    }
}

async function handleForgotPassword(e) {
    if (e) e.preventDefault();

    const username = document.getElementById("forgot-username").value;
    const email = document.getElementById("forgot-email").value;
    const newPassword = document.getElementById("forgot-new-password").value;
    const confirmPassword = document.getElementById("forgot-confirm-password").value;
    
    const errorEl = document.getElementById("forgot-error");
    const successEl = document.getElementById("forgot-success");

    if (errorEl) errorEl.textContent = "";
    if (successEl) successEl.textContent = "";

    if (newPassword !== confirmPassword) {
        if (errorEl) errorEl.textContent = "New passwords do not match.";
        return;
    }

    try {
        const payload = {
            username: username,
            email: email,
            new_password: newPassword,
            confirm_new_password: confirmPassword
        };

        const response = await fetch(`${API_BASE}/auth/reset-password`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const err = await response.json();
            let errMsg = err.detail || "Failed to reset password.";
            if (Array.isArray(err.detail)) {
                errMsg = err.detail.map(d => d.msg).join(", ");
            }
            throw new Error(errMsg);
        }

        const data = await response.json();
        if (successEl) successEl.textContent = data.message || "Password has been reset successfully!";
        
        // Clear fields
        document.getElementById("forgot-username").disabled = false;
        document.getElementById("forgot-email").disabled = false;
        document.getElementById("forgot-username").value = "";
        document.getElementById("forgot-email").value = "";
        document.getElementById("forgot-new-password").value = "";
        document.getElementById("forgot-confirm-password").value = "";

        setTimeout(() => {
            toggleAuthSection("signin");
            const usernameInput = document.getElementById("username");
            if (usernameInput) usernameInput.value = username;
        }, 3000);
    } catch (err) {
        if (errorEl) errorEl.textContent = err.message;
    }
}

async function showChangePasswordModal() {
    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    
    container.innerHTML = `
        <h2>Change Password</h2>
        <form id="change-password-form" style="margin-top: 16px;">
            <div class="input-group">
                <label for="change-old-password">Current Password</label>
                <input type="password" id="change-old-password" required placeholder="Enter current password">
            </div>
            <div class="input-group">
                <label for="change-new-password">New Password</label>
                <input type="password" id="change-new-password" required placeholder="Min 6 characters" minlength="6">
            </div>
            <div class="input-group">
                <label for="change-confirm-password">Confirm New Password</label>
                <input type="password" id="change-confirm-password" required placeholder="Confirm new password" minlength="6">
            </div>
            <button type="submit" class="btn-primary" style="margin-top: 20px; width: 100%;">
                <i class="ti ti-check"></i> Update Password
            </button>
            <div id="change-password-error" class="error-msg" style="margin-top: 12px;"></div>
            <div id="change-password-success" class="error-msg" style="margin-top: 12px; background: var(--success-bg); color: var(--success-text);"></div>
        </form>
    `;

    const changeForm = document.getElementById("change-password-form");
    if (changeForm) {
        changeForm.onsubmit = handleChangePassword;
    }
}

async function handleChangePassword(e) {
    e.preventDefault();
    const oldPassword = document.getElementById("change-old-password").value;
    const newPassword = document.getElementById("change-new-password").value;
    const confirmPassword = document.getElementById("change-confirm-password").value;

    const errorEl = document.getElementById("change-password-error");
    const successEl = document.getElementById("change-password-success");

    if (errorEl) errorEl.textContent = "";
    if (successEl) successEl.textContent = "";

    if (newPassword !== confirmPassword) {
        if (errorEl) errorEl.textContent = "New passwords do not match.";
        return;
    }

    try {
        const payload = {
            old_password: oldPassword,
            new_password: newPassword,
            confirm_new_password: confirmPassword
        };

        const response = await fetch(`${API_BASE}/auth/change-password`, {
            method: "POST",
            headers: {
                "Authorization": `Bearer ${TOKEN}`,
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || "Failed to change password.");
        }

        if (successEl) successEl.textContent = "Password changed successfully!";
        
        // Clear fields
        document.getElementById("change-old-password").value = "";
        document.getElementById("change-new-password").value = "";
        document.getElementById("change-confirm-password").value = "";

        setTimeout(() => {
            closeModal();
        }, 2000);
    } catch (err) {
        if (errorEl) errorEl.textContent = err.message;
    }
}

function handleGlobalSearch() {
    const query = document.getElementById("global-search-input").value.toLowerCase();
    const activeViewEl = document.querySelector(".view.active");
    if (!activeViewEl) return;
    const viewId = activeViewEl.id;

    if (viewId === "view-inventory") {
        const rows = document.querySelectorAll("#inventory-table-full tbody tr");
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(query) ? "" : "none";
        });
    } else if (viewId === "view-overview") {
        const rows = document.querySelectorAll("#inventory-table-mini tbody tr");
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(query) ? "" : "none";
        });
    } else if (viewId === "view-locations") {
        const cards = document.querySelectorAll("#locations-grid .simple-card");
        cards.forEach(card => {
            const text = card.textContent.toLowerCase();
            card.style.display = text.includes(query) ? "" : "none";
        });
    } else if (viewId === "view-industries-config") {
        const cards = document.querySelectorAll("#industries-grid .simple-card");
        cards.forEach(card => {
            const text = card.textContent.toLowerCase();
            card.style.display = text.includes(query) ? "" : "none";
        });
    } else if (viewId === "view-transactions") {
        const rows = document.querySelectorAll("#transactions-table tbody tr");
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(query) ? "" : "none";
        });
    } else if (viewId === "view-users") {
        const rows = document.querySelectorAll("#users-table tbody tr");
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(query) ? "" : "none";
        });
    } else if (viewId === "view-audit-log") {
        const rows = document.querySelectorAll("#audit-log-table tbody tr");
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(query) ? "" : "none";
        });
    }
}

function handleLogout() {
    localStorage.removeItem("inventory_token");
    localStorage.removeItem("inventory_user");
    window.location.reload();
}

// ─── UI Rendering ──────────────────────────────────────────
function showScreen(screenId) {
    document.querySelectorAll(".screen").forEach(s => {
        s.classList.remove("active");
    });
    const el = document.getElementById(screenId);
    if (el) {
        el.classList.add("active");
    }
}

function switchView(viewId) {
    // Reset search input when switching views
    const searchInput = document.getElementById("global-search-input");
    if (searchInput) searchInput.value = "";

    // Update active nav item if triggered externally
    document.querySelectorAll(".nav-item").forEach(i => {
        if (i.getAttribute("data-view") === viewId) {
            i.classList.add("active");
        } else {
            i.classList.remove("active");
        }
    });

    document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
    const target = document.getElementById(`view-${viewId}`);
    if (target) {
        target.classList.add("active");

        // Load data based on view
        if (viewId === "overview" || viewId === "dashboard") loadDashboard();
        if (viewId === "inventory") loadFullInventory();
        if (viewId === "ai-insights") loadAIDashboard();
        if (viewId === "ai-forecasting") loadAIForecasting();
        if (viewId === "ai-anomalies") loadAIAnomalies();
        if (viewId === "transactions") loadFullTransactions();
        if (viewId === "audit-log") loadAuditLog();
        if (viewId === "locations") loadLocations();
        if (viewId === "industries-config") loadIndustriesConfig();
        if (viewId === "users") loadUsers();
    }

    // Dynamically update counts on sidebar badges
    updateSidebarBadges();
    updateAddItemButtonVisibility();
}

function updateAddItemButtonVisibility() {
    const addItemBtn = document.getElementById("add-item-btn");
    if (!addItemBtn) return;
    if (!CURRENT_USER) {
        addItemBtn.style.display = "none";
        return;
    }
    const isAdminOrManager = CURRENT_USER.role === 'admin' || CURRENT_USER.role === 'manager';
    const isRetailClerk = CURRENT_USER.role === 'store_clerk' && CURRENT_INDUSTRY === 'retail';
    if (isAdminOrManager || isRetailClerk) {
        addItemBtn.style.display = "";
    } else {
        addItemBtn.style.display = "none";
    }
}

function updateUserUI() {
    if (!CURRENT_USER) return;
    const nameEl = document.getElementById("display-username");
    const roleEl = document.getElementById("display-role");
    const avatarElTop = document.getElementById("user-avatar-top");
    const avatarElBot = document.getElementById("user-avatar-bottom");

    if (nameEl) nameEl.textContent = CURRENT_USER.username;
    
    if (roleEl) {
        const formattedRole = CURRENT_USER.role.replace("_", " ").replace(/\b\w/g, c => c.toUpperCase());
        roleEl.textContent = formattedRole;
    }

    const initials = CURRENT_USER.username.substring(0, 2).toUpperCase();
    if (avatarElTop) avatarElTop.textContent = initials;
    if (avatarElBot) avatarElBot.textContent = initials;

    // Dynamically show/hide admin config sidebar items
    const configItems = document.querySelectorAll('.nav-item[data-view="industries-config"], .nav-item[data-view="users"], .nav-item[data-view="audit-log"]');
    configItems.forEach(el => {
        if (CURRENT_USER.role === "admin") {
            el.style.display = "";
        } else {
            el.style.display = "none";
        }
    });

    // Dynamically show/hide Add Item button
    updateAddItemButtonVisibility();
}

async function apiFetch(endpoint, options = {}) {
    const headers = {
        "Authorization": `Bearer ${TOKEN}`,
        ...options.headers
    };
    
    let body = options.body;
    if (body && typeof body === "object" && !(body instanceof FormData)) {
        body = JSON.stringify(body);
        headers["Content-Type"] = "application/json";
    }

    const response = await fetch(`${API_BASE}${endpoint}`, {
        method: options.method || "GET",
        headers: headers,
        body: body
    });
    if (response.status === 401) return handleLogout();
    return response.ok ? await response.json() : null;
}

async function loadIndustries() {
    const menu = document.getElementById("industry-dropdown-menu");
    const label = document.getElementById("industry-dropdown-label");
    const container = document.querySelector(".custom-dropdown-container");
    if (!menu || !label) return;

    const isAdmin = CURRENT_USER && CURRENT_USER.role === 'admin';
    const industries = await apiFetch("/industries");

    if (industries) {
        if (!isAdmin && CURRENT_USER.industry_name) {
            CURRENT_INDUSTRY = CURRENT_USER.industry_name;
            if (container) container.style.display = "none";
        }

        let html = isAdmin ? `<div class="custom-dropdown-item ${CURRENT_INDUSTRY === '' ? 'selected' : ''}" data-value="">All Industries</div>` : '';

        industries.forEach(ind => {
            const isSelected = CURRENT_INDUSTRY === ind.name;
            const displayName = ind.name.charAt(0).toUpperCase() + ind.name.slice(1);
            if (isSelected) label.textContent = displayName;
            html += `<div class="custom-dropdown-item ${isSelected ? 'selected' : ''}" data-value="${ind.name}">${displayName}</div>`;
        });

        if (CURRENT_INDUSTRY === "") label.textContent = "All";

        menu.innerHTML = html;

        menu.querySelectorAll(".custom-dropdown-item").forEach(item => {
            item.onclick = (e) => {
                CURRENT_INDUSTRY = e.target.dataset.value;
                label.textContent = e.target.textContent === "All Industries" ? "All" : e.target.textContent;
                menu.classList.remove("active");

                menu.querySelectorAll(".custom-dropdown-item").forEach(i => i.classList.remove("selected"));
                e.target.classList.add("selected");

                // Reload current view
                const activeView = document.querySelector(".view.active").id.replace("view-", "");
                switchView(activeView);
            };
        });
    }
}

// ─── Data Loaders ────────────────────────────────────────

function getExpiryFromAttrs(attributes) {
    if (!attributes) return null;
    for (const key of Object.keys(attributes)) {
        if (key.toLowerCase().includes("expiry") && attributes[key]) {
            return attributes[key];
        }
    }
    return null;
}

function getStatusPill(qty, attributes = null) {
    const expiryStr = getExpiryFromAttrs(attributes);
    if (expiryStr) {
        try {
            // Replace any single digit month/day parts with two digit parts for standard ISO parsing compatibility
            let formatted = expiryStr.trim();
            const parts = formatted.split(/[-/]/);
            if (parts.length === 3) {
                // assume YYYY-M-D or similar, ensure standard format YYYY-MM-DD
                let y = parts[0], m = parts[1], d = parts[2];
                if (y.length === 4) {
                    if (m.length === 1) m = "0" + m;
                    if (d.length === 1) d = "0" + d;
                    formatted = `${y}-${m}-${d}`;
                } else if (d.length === 4) {
                    // assumed D-M-YYYY or M-D-YYYY
                    if (y.length === 1) y = "0" + y;
                    if (m.length === 1) m = "0" + m;
                    // Let's assume standard format ISO parsing fallback
                    formatted = `${d}-${m}-${y}`;
                }
            }
            const expDate = new Date(formatted);
            const today = new Date();
            today.setHours(0,0,0,0);
            if (!isNaN(expDate.getTime()) && expDate <= today) {
                return `<span class="status-pill critical">Expired</span>`;
            }
        } catch (e) {
            console.error("Error parsing expiry date", e);
        }
    }
    if (qty > 10) return `<span class="status-pill active">Active</span>`;
    if (qty > 0) return `<span class="status-pill low">Low Stock</span>`;
    return `<span class="status-pill critical">Critical</span>`;
}

async function loadDashboard() {
    const totalEl = document.getElementById("stat-total-items");
    const lowEl = document.getElementById("stat-low-stock");
    const expiryEl = document.getElementById("stat-expiry-risk");
    const outOfStockEl = document.getElementById("stat-out-of-stock");

    // Fetch all required resources in parallel
    const [
        items,
        lowStockItems,
        expiringItems,
        expiryRisks
    ] = await Promise.all([
        apiFetch(`/reports/stock?industry=${encodeURIComponent(CURRENT_INDUSTRY)}`),
        apiFetch(`/reports/low-stock`),
        apiFetch(`/reports/expiring-soon`),
        apiFetch(`/dashboard/expiry-risks?industry=${encodeURIComponent(CURRENT_INDUSTRY)}`)
    ]);

    const safeItems = items || [];
    const safeLowStock = lowStockItems || [];
    const safeExpiring = expiringItems || [];
    const safeExpiry = expiryRisks || { items: [] };

    let filteredLowStock = safeLowStock;
    let filteredExpiring = safeExpiring;
    if (CURRENT_INDUSTRY) {
        filteredLowStock = filteredLowStock.filter(i => i.industry_name === CURRENT_INDUSTRY);
        filteredExpiring = filteredExpiring.filter(i => i.industry_name === CURRENT_INDUSTRY);
    }

    const outOfStockCount = safeItems.filter(item => item.quantity === 0).length;

    if (totalEl) totalEl.textContent = safeItems.length;
    if (lowEl) lowEl.textContent = filteredLowStock.length;
    if (expiryEl) expiryEl.textContent = filteredExpiring.length;
    if (outOfStockEl) outOfStockEl.textContent = outOfStockCount;

    const notifDot = document.querySelector(".notification-dot");
    if (notifDot) {
        notifDot.style.display = (filteredLowStock.length > 0 || filteredExpiring.length > 0) ? "block" : "none";
    }

    // Last updated timestamp
    const lut = document.getElementById("last-updated-text");
    if (lut) {
        const timeStr = new Date().toLocaleTimeString();
        lut.textContent = `Last updated: ${timeStr}`;
    }

    // Setup Click Behaviors for Stat Cards
    const expCard = document.getElementById("expiry-risk-stat-card");
    if (expCard) {
        expCard.onclick = () => {
            const banner = document.getElementById("expiry-risk-banner-card");
            if (banner && banner.style.display !== "none") {
                banner.scrollIntoView({ behavior: "smooth" });
            }
        };
    }

    const oosCard = document.getElementById("out-of-stock-stat-card");
    if (oosCard) {
        oosCard.onclick = () => {
            switchView("inventory");
        };
    }

    // Render Expiry Risk Banner (ROW 3)
    const bannerCard = document.getElementById("expiry-risk-banner-card");
    const bannerTitle = document.getElementById("expiry-banner-title");
    const bannerTableBody = document.querySelector("#expiry-risk-table tbody");

    if (bannerCard && bannerTitle && bannerTableBody) {
        const hasExpiryRisk = safeExpiry.items && safeExpiry.items.length > 0;
        if (hasExpiryRisk && !isExpiryBannerDismissed) {
            bannerCard.style.display = "block";
            bannerTitle.innerHTML = `<i class="ti ti-alert-triangle"></i> Expiry Risk — ${safeExpiry.items.length} items need attention`;
            
            bannerTableBody.innerHTML = "";
            safeExpiry.items.forEach(item => {
                const borderColors = { high: "#EF4444", medium: "#F59E0B", low: "#22C55E" };
                const badgeClasses = { high: "critical", medium: "low", low: "active" };
                const borderColor = borderColors[item.risk_level] || "#22C55E";
                const badgeClass = badgeClasses[item.risk_level] || "active";

                bannerTableBody.insertAdjacentHTML("beforeend", `
                    <tr style="border-left: 3px solid ${borderColor};">
                        <td><div style="font-weight:600; font-size:13px; padding-left: 8px;">${item.name}</div></td>
                        <td><code>${item.sku}</code></td>
                        <td>${item.days_until_expiry} days (${item.expiry_date})</td>
                        <td><span class="status-pill ${badgeClass}">${item.risk_level.toUpperCase()}</span></td>
                        <td style="font-size:12px; color:var(--text-secondary);">${item.suggested_action}</td>
                    </tr>
                `);
            });
        } else {
            bannerCard.style.display = "none";
        }
    }

    // Render Industry Breakdown Pills (ROW 2)
    const pillsContainer = document.getElementById("industry-pills-container");
    const pillsNote = document.getElementById("industry-total-note");
    if (pillsContainer) {
        pillsContainer.innerHTML = "";
        
        const industryCounts = {};
        safeItems.forEach(item => {
            const indName = item.industry_name || "other";
            industryCounts[indName] = (industryCounts[indName] || 0) + 1;
        });

        const industryColors = {
            retail: { dot: "#4F6EF7", text: "#3451D1", bg: "#EEF1FF" },
            healthcare: { dot: "#EF4444", text: "#991B1B", bg: "#FEE2E2" },
            manufacturing: { dot: "#F59E0B", text: "#92400E", bg: "#FEF3C7" },
            agriculture: { dot: "#22C55E", text: "#166534", bg: "#DCFCE7" },
            it_assets: { dot: "#A855F7", text: "#5B21B6", bg: "#EDE9FE" }
        };

        const activeInds = Object.keys(industryCounts);

        if (pillsNote) {
            pillsNote.textContent = `Across ${activeInds.length} active industries · ${safeItems.length} items total`;
        }

        activeInds.forEach(indName => {
            const count = industryCounts[indName];
            const cfg = industryColors[indName] || { dot: "#9499B0", text: "#1a1a2e", bg: "#F4F6FB" };
            
            const isSelected = ACTIVE_PILL_INDUSTRY === indName;
            const borderStyle = isSelected ? `1.5px solid ${cfg.dot}` : `1.5px solid #E2E5EE`;
            const bgStyle = isSelected ? `${cfg.bg}` : `#ffffff`;
            
            const pillEl = document.createElement("div");
            pillEl.style.cssText = `background: ${bgStyle}; border: ${borderStyle}; border-radius: 20px; padding: 6px 14px; display: inline-flex; align-items: center; gap: 8px; cursor: pointer; transition: all 0.2s;`;
            
            const indDisplayName = indName.charAt(0).toUpperCase() + indName.slice(1);
            
            pillEl.innerHTML = `
                <span style="display:inline-block; width:8px; height:8px; border-radius:50%; background:${cfg.dot};"></span>
                <span style="font-size:12px; font-weight:600; color:var(--text-primary);">${indDisplayName}</span>
                <span style="background:${cfg.bg}; color:${cfg.text}; font-size:10px; font-weight:700; padding:2px 6px; border-radius:10px;">${count}</span>
            `;
            
            pillEl.onclick = () => {
                if (ACTIVE_PILL_INDUSTRY === indName) {
                    ACTIVE_PILL_INDUSTRY = null;
                } else {
                    ACTIVE_PILL_INDUSTRY = indName;
                }
                loadDashboard();
            };
            
            pillsContainer.appendChild(pillEl);
        });
    }

    // Removed transaction activity and warehouse distribution chart rendering

    // Populate Critical Alerts list
    const alertsContainer = document.getElementById("alerts-list");
    if (alertsContainer) {
        let alertsHtml = "";
        
        filteredLowStock.forEach(item => {
            alertsHtml += `
                <div class="alert-item">
                    <div class="alert-dot red"></div>
                    <div class="alert-content">
                        <div class="alert-text"><strong>${item.sku}</strong> has dropped below critical reorder threshold (Stock: ${item.quantity}).</div>
                        <div class="alert-time">Urgent</div>
                    </div>
                </div>
            `;
        });
        
        filteredExpiring.forEach(item => {
            const expiryDate = getExpiryFromAttrs(item.attributes) || "N/A";
            alertsHtml += `
                <div class="alert-item">
                    <div class="alert-dot amber"></div>
                    <div class="alert-content">
                        <div class="alert-text"><strong>${item.sku}</strong> expires soon (Expiry: ${expiryDate}).</div>
                        <div class="alert-time">Attention</div>
                    </div>
                </div>
            `;
        });
        
        if (!alertsHtml) {
            alertsHtml = '<div class="label-meta" style="text-align: center; padding: 16px;">No critical alerts. All systems operational.</div>';
        }
        
        alertsContainer.innerHTML = alertsHtml;
    }

    // Populate Inventory Health Table with mini-table-filter support
    const tbody = document.querySelector("#inventory-table-mini tbody");
    const filterStatus = document.getElementById("mini-table-filter-status");
    if (tbody) {
        tbody.innerHTML = "";
        
        let displayedItems = safeItems;
        if (ACTIVE_PILL_INDUSTRY) {
            displayedItems = safeItems.filter(item => item.industry_name === ACTIVE_PILL_INDUSTRY);
            if (filterStatus) {
                const displayInd = ACTIVE_PILL_INDUSTRY.charAt(0).toUpperCase() + ACTIVE_PILL_INDUSTRY.slice(1);
                filterStatus.innerHTML = `Showing: ${displayInd} (${displayedItems.length} items) <button id="mini-table-filter-clear" style="border: none; background: none; color: var(--primary); font-size: 12px; cursor: pointer; padding: 0 2px; line-height: 1;">&times;</button>`;
                filterStatus.style.display = "inline-flex";
                
                const clearBtn = document.getElementById("mini-table-filter-clear");
                if (clearBtn) {
                    clearBtn.onclick = (e) => {
                        e.stopPropagation();
                        ACTIVE_PILL_INDUSTRY = null;
                        loadDashboard();
                    };
                }
            }
        } else {
            if (filterStatus) {
                filterStatus.style.display = "none";
            }
        }

        if (displayedItems.length === 0) {
            tbody.innerHTML = `<tr><td colspan="4" style="text-align: center; padding: 16px; color: var(--text-muted);">No items found for this industry.</td></tr>`;
        } else {
            displayedItems.forEach(item => {
                tbody.insertAdjacentHTML("beforeend", `
                    <tr>
                        <td>
                            <div class="item-cell">
                                <span class="name">${item.name}</span>
                                <span class="sku">${item.sku}</span>
                            </div>
                        </td>
                        <td>${item.category}</td>
                        <td>${item.quantity}</td>
                        <td>${getStatusPill(item.quantity, item.attributes)}</td>
                    </tr>
                `);
            });
        }
    }

    // Removed recent transactions and pending approvals rendering

    updateSidebarBadges();
}

async function approvePendingTransaction(txId) {
    try {
        const response = await apiFetch(`/transactions/${txId}/approve`, { method: "PUT" });
        if (response) {
            showNotification("Transaction approved successfully", "success");
            const row = document.getElementById(`pending-row-${txId}`);
            if (row) {
                row.style.opacity = "0";
                row.style.transform = "translateX(50px)";
                setTimeout(() => {
                    row.remove();
                    loadDashboard();
                }, 300);
            } else {
                loadDashboard();
            }
        } else {
            showNotification("Failed to approve transaction", "error");
        }
    } catch (e) {
        showNotification("Error: " + e.message, "error");
    }
}

async function rejectPendingTransaction(txId) {
    try {
        const response = await apiFetch(`/transactions/${txId}/reject`, { method: "PUT" });
        if (response) {
            showNotification("Transaction rejected", "info");
            const row = document.getElementById(`pending-row-${txId}`);
            if (row) {
                row.style.opacity = "0";
                row.style.transform = "translateX(50px)";
                setTimeout(() => {
                    row.remove();
                    loadDashboard();
                }, 300);
            } else {
                loadDashboard();
            }
        } else {
            showNotification("Failed to reject transaction", "error");
        }
    } catch (e) {
        showNotification("Error: " + e.message, "error");
    }
}

function dismissExpiryBanner() {
    isExpiryBannerDismissed = true;
    const banner = document.getElementById("expiry-risk-banner-card");
    if (banner) {
        banner.style.display = "none";
    }
}

window.approvePendingTransaction = approvePendingTransaction;
window.rejectPendingTransaction = rejectPendingTransaction;
window.dismissExpiryBanner = dismissExpiryBanner;

async function loadFullInventory() {
    const data = await apiFetch(`/items?industry=${encodeURIComponent(CURRENT_INDUSTRY)}`);
    const tbody = document.querySelector("#inventory-table-full tbody");
    if (!tbody || !data || !data.items) return;

    tbody.innerHTML = "";
    const isAdminOrManager = CURRENT_USER && (CURRENT_USER.role === 'admin' || CURRENT_USER.role === 'manager');
    data.items.forEach(item => {
        tbody.insertAdjacentHTML("beforeend", `
            <tr>
                <td>
                    <div class="item-cell">
                        <span class="name">${item.name}</span>
                        <span class="sku">${item.sku}</span>
                    </div>
                </td>
                <td>${item.category}</td>
                <td>${item.quantity}</td>
                <td>${item.industry_name}</td>
                <td>${getStatusPill(item.quantity, item.attributes)}</td>
                <td>
                    <div class="table-actions">
                        <button onclick="viewItemDetail('${item.sku}')" class="btn-icon" title="View Details"><i class="ti ti-eye"></i></button>
                        ${isAdminOrManager ? `
                            <button onclick="editItem('${item.sku}')" class="btn-icon" title="Edit"><i class="ti ti-edit"></i></button>
                            <button onclick="deleteItem('${item.sku}')" class="btn-icon" title="Delete"><i class="ti ti-trash"></i></button>
                        ` : ''}
                    </div>
                </td>
            </tr>
        `);
    });
}

async function loadFullTransactions() {
    const data = await apiFetch(`/transactions/history?industry_name=${encodeURIComponent(CURRENT_INDUSTRY)}`);
    const tbody = document.querySelector("#transactions-table tbody");
    if (tbody && data) {
        tbody.innerHTML = data.map(t => {
            const date = new Date(t.timestamp).toLocaleDateString();
            const statusClass = t.status ? t.status.toLowerCase() : "approved";
            const statusLabel = t.status ? t.status.charAt(0).toUpperCase() + t.status.slice(1) : "Approved";
            
            const isPending = t.status === "pending";
            const canApprove = CURRENT_USER && (CURRENT_USER.role === "admin" || CURRENT_USER.role === "manager");
            
            let actionButtons = `
                <button class="btn-icon" title="View" onclick="viewItemDetail('${t.item_sku}')"><i class="ti ti-search"></i></button>
            `;
            
            if (isPending && canApprove) {
                actionButtons += `
                    <button class="btn-icon" title="Approve" onclick="approveTransaction(${t.id})" style="color: #2e7d32;"><i class="ti ti-check"></i></button>
                    <button class="btn-icon" title="Reject" onclick="rejectTransaction(${t.id})" style="color: #c62828;"><i class="ti ti-x"></i></button>
                `;
            }

            return `
                <tr>
                    <td>${date}</td>
                    <td>
                        <div class="item-cell">
                            <span class="sku">${t.item_sku}</span>
                        </div>
                    </td>
                    <td>${t.transaction_type}</td>
                    <td>${t.change > 0 ? '+' + t.change : t.change}</td>
                    <td><span class="status-pill ${statusClass}">${statusLabel}</span></td>
                    <td>${t.username}</td>
                    <td>
                        <div class="table-actions">
                            ${actionButtons}
                        </div>
                    </td>
                </tr>
            `;
        }).join('');
    }
}

async function approveTransaction(id) {
    if (!confirm("Are you sure you want to approve this transaction?")) return;
    const res = await fetch(`${API_BASE}/transactions/${id}/approve`, {
        method: "PUT",
        headers: { 
            "Authorization": `Bearer ${TOKEN}`,
            "Content-Type": "application/json"
        }
    });
    if (res.ok) {
        alert("Transaction approved successfully!");
        loadDashboard();
        loadFullTransactions();
    } else {
        const err = await res.json();
        alert("Error: " + (err.detail || "Failed to approve transaction"));
    }
}

async function rejectTransaction(id) {
    if (!confirm("Are you sure you want to reject this transaction?")) return;
    const res = await fetch(`${API_BASE}/transactions/${id}/reject`, {
        method: "PUT",
        headers: { 
            "Authorization": `Bearer ${TOKEN}`,
            "Content-Type": "application/json"
        }
    });
    if (res.ok) {
        alert("Transaction rejected successfully!");
        loadDashboard();
        loadFullTransactions();
    } else {
        const err = await res.json();
        alert("Error: " + (err.detail || "Failed to reject transaction"));
    }
}

async function loadAuditLog() {
    const data = await apiFetch("/reports/audit-logs");
    const tbody = document.querySelector("#audit-log-table tbody");
    if (tbody && data) {
        tbody.innerHTML = data.map(log => `
            <tr>
                <td>${new Date(log.timestamp).toLocaleString()}</td>
                <td>${log.username}</td>
                <td><span class="status-pill info">${log.method}</span></td>
                <td class="mono">${log.endpoint}</td>
            </tr>
        `).join('');
    }
}

async function loadAIDashboard() {
    const container = document.getElementById("ai-dashboard-container");
    const headerCard = document.getElementById("ai-insights-header-card");
    const analysisText = document.getElementById("ai-insights-analysis-text");
    
    if (!container) return;
    if (!CURRENT_INDUSTRY) {
        container.innerHTML = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">Select an industry to view insights.</p>';
        if (headerCard) headerCard.innerHTML = '';
        if (analysisText) analysisText.innerHTML = 'Select an industry to run cognitive inventory analysis.';
        if (window.insightsChartInstance) {
            window.insightsChartInstance.destroy();
            window.insightsChartInstance = null;
        }
        const canvas = document.getElementById("ai-insights-chart");
        if (canvas) {
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, canvas.width, canvas.height);
        }
        const reorderContainer = document.getElementById("ai-reorder-container");
        if (reorderContainer) {
            reorderContainer.innerHTML = '<p class="label-meta" style="text-align: center;">Select an industry to view recommendations.</p>';
        }
        return;
    }

    container.innerHTML = "<p>Running real-time cognitive insights analysis...</p>";
    
    const data = await apiFetch(`/ai/dashboard/${encodeURIComponent(CURRENT_INDUSTRY)}`);
    if (!data) {
        container.innerHTML = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">Failed to load cognitive insights.</p>';
        return;
    }

    const total = data.total_items || 0;
    const lowCount = (data.low_stock_items || []).length;
    const anomalyCount = (data.anomalies || []).length;
    const expiryCount = (data.expiry_risks || []).length;
    const healthyCount = Math.max(0, total - lowCount - anomalyCount - expiryCount);

    // Calculate Health Score
    let healthScore = 100;
    if (total > 0) {
        const penalty = (lowCount * 15 + anomalyCount * 25 + expiryCount * 20);
        healthScore = Math.max(0, Math.min(100, Math.round(100 - (penalty / total))));
    }

    let healthColor = 'var(--success-text)';
    let healthBg = 'var(--success-bg)';
    let healthText = 'Optimal Health';
    if (healthScore < 50) {
        healthColor = 'var(--danger-text)';
        healthBg = 'var(--danger-bg)';
        healthText = 'Critical Action Needed';
    } else if (healthScore < 80) {
        healthColor = 'var(--warning-text)';
        healthBg = 'var(--warning-bg)';
        healthText = 'Warning State';
    }

    // Populate Top Metrics Bar
    if (headerCard) {
        headerCard.innerHTML = `
            <div class="stat-card">
                <div class="stat-icon blue"><i class="ti ti-box"></i></div>
                <div class="stat-data">
                    <h3>TOTAL INDUSTRY SKUS</h3>
                    <p>${total}</p>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-icon red"><i class="ti ti-alert-triangle"></i></div>
                <div class="stat-data">
                    <h3>LOW STOCK ITEMS</h3>
                    <p>${lowCount}</p>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-icon purple"><i class="ti ti-activity"></i></div>
                <div class="stat-data">
                    <h3>ACTIVE ANOMALIES</h3>
                    <p>${anomalyCount}</p>
                </div>
            </div>
            <div class="stat-card" style="background: ${healthBg}">
                <div class="stat-icon" style="color: ${healthColor}"><i class="ti ti-shield-check"></i></div>
                <div class="stat-data">
                    <h3 style="color: ${healthColor}">PROFILE HEALTH</h3>
                    <p style="color: ${healthColor}; font-size: 20px;">${healthScore}% <span style="font-size:10px; font-weight:600; display:block;">${healthText}</span></p>
                </div>
            </div>
        `;
    }

    // Populate Analysis Text
    if (analysisText) {
        analysisText.innerHTML = `
            <p style="margin-bottom: 12px;">We conducted an automated cognitive analysis of the <strong>${CURRENT_INDUSTRY.charAt(0).toUpperCase() + CURRENT_INDUSTRY.slice(1)}</strong> industry catalog.</p>
            <p style="margin-bottom: 12px;">The system currently monitors <strong>${total} active items</strong>. Based on current sales velocity, replenishment cycles, and recent transactional logs, the active profile holds an inventory health score of <strong>${healthScore}%</strong>.</p>
            <p style="margin-bottom: 12px;">
                ${lowCount > 0 
                    ? `• <strong>${lowCount} items</strong> have dropped below safe reorder thresholds. Replenish immediately to avoid stockout bottlenecks.<br>` 
                    : '• Reorder thresholds are completely optimal. No imminent stockouts detected.<br>'}
                ${anomalyCount > 0 
                    ? `• <strong>${anomalyCount} anomalies</strong> were identified, representing abnormal spikes or dips in transaction frequency.<br>` 
                    : '• Transaction volume remains stable and aligned with historical run-rates.<br>'}
                ${expiryCount > 0 
                    ? `• <strong>${expiryCount} items</strong> represent moderate or high shelf-life expiration risk.<br>` 
                    : '• Expiry risks are fully mitigated for active stock.<br>'}
            </p>
            <p style="font-weight: 500; color: var(--primary);">Recommendation: ${healthScore < 80 ? 'Prioritize flagged reorders and inspect transaction logs for anomalous volume adjustments.' : 'Profile is running optimally. Continue tracking standard replenishment cycles.'}</p>
        `;
    }

    // Draw Doughnut Chart
    const ctx = document.getElementById("ai-insights-chart");
    if (ctx) {
        if (window.insightsChartInstance) {
            window.insightsChartInstance.destroy();
        }
        window.insightsChartInstance = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Optimal Stock', 'Low Stock Alert', 'Anomalies', 'Expiry Risks'],
                datasets: [{
                    data: [healthyCount, lowCount, anomalyCount, expiryCount],
                    backgroundColor: ['#4F6EF7', '#F59E0B', '#EF4444', '#8B5CF6'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            boxWidth: 10,
                            font: { size: 10 }
                        }
                    }
                },
                cutout: '70%'
            }
        });
    }

    // Render Intelligent Reorders
    const reorderContainer = document.getElementById("ai-reorder-container");
    if (reorderContainer) {
        if (data.low_stock_items && data.low_stock_items.length > 0) {
            reorderContainer.innerHTML = data.low_stock_items.map(f => `
                <div style="background: #fff; padding: 12px; border-radius: 8px; border-left: 4px solid var(--warning-text); box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 6px 0; color: var(--warning-text); font-size: 13px;">${f.action.toUpperCase()}: ${f.sku}</h4>
                    <p style="margin: 2px 0; font-size: 12px;">Quantity: <strong>${f.recommended_qty} units</strong></p>
                    <p style="margin: 2px 0; font-size: 12px;">Supplier: <strong>${f.suggested_supplier || 'Primary Supplier'}</strong></p>
                    <p style="margin: 2px 0; font-size: 12px;">Urgency: <strong>${f.reorder_urgency}</strong> (${(f.days_until_stockout || 0).toFixed(1)} days to stockout)</p>
                    <p style="margin: 8px 0 0 0; font-size: 11px; color: var(--text-secondary); line-height: 1.4;"><em>Reason: ${f.reason}</em></p>
                </div>
            `).join('');
        } else {
            reorderContainer.innerHTML = '<p class="label-meta" style="text-align: center; margin:0;">No intelligent reorders needed at this time.</p>';
        }
    }

    // Render detailed recommended actions list
    let html = '';

    if (data.anomalies && data.anomalies.length > 0) {
        html += data.anomalies.map(a => `
            <div class="simple-card" style="border-left: 4px solid var(--danger-text)">
                <h4 style="color: var(--danger-text); display:flex; align-items:center; gap:6px;"><i class="ti ti-activity"></i> Anomaly Spike: ${a.sku}</h4>
                <p>Status: <strong>Spike Detected</strong></p>
                <p>Anomaly Score: <strong>${a.score.toFixed(1)}</strong></p>
                <p class="label-meta" style="margin-top:12px;">Diagnostic Summary</p>
                <p>${a.message}</p>
            </div>
        `).join('');
    }

    if (data.expiry_risks && data.expiry_risks.length > 0) {
        html += data.expiry_risks.map(e => `
            <div class="simple-card" style="border-left: 4px solid #8B5CF6">
                <h4 style="color: #8B5CF6; display:flex; align-items:center; gap:6px;"><i class="ti ti-clock"></i> Expiry Alert: ${e.sku}</h4>
                <p>Risk Level: <strong>${e.risk_level.toUpperCase()}</strong></p>
                <p>Days Remaining: <strong>${e.days_until_expiry} days</strong></p>
                <p class="label-meta" style="margin-top:12px;">Suggested Mitigation</p>
                <p>${e.suggested_action}</p>
            </div>
        `).join('');
    }

    if (!html) {
        html = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">No recommended actions at this time. All inventory is stable.</p>';
    }
    container.innerHTML = html;
}

async function loadAIForecasting() {
    const container = document.getElementById("ai-forecasting-container");
    const headerCard = document.getElementById("ai-forecasting-header-card");
    
    if (!container) return;
    if (!CURRENT_INDUSTRY) {
        container.innerHTML = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">Select an industry to view forecasting.</p>';
        if (headerCard) headerCard.innerHTML = '';
        if (window.forecastingChartInstance) {
            window.forecastingChartInstance.destroy();
            window.forecastingChartInstance = null;
        }
        const canvas = document.getElementById("ai-forecasting-chart");
        if (canvas) {
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, canvas.width, canvas.height);
        }
        return;
    }

    container.innerHTML = "<p>Computing predictive demand algorithms...</p>";
    
    const itemsData = await apiFetch(`/items?industry=${encodeURIComponent(CURRENT_INDUSTRY)}`);
    const data = await apiFetch(`/ai/dashboard/${encodeURIComponent(CURRENT_INDUSTRY)}`);
    
    if (!data || !itemsData || !itemsData.items) {
        container.innerHTML = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">Failed to compute forecasting trends.</p>';
        return;
    }

    const forecasts = data.forecasts || [];
    const items = itemsData.items || [];
    
    // Create stock lookup table
    const stockMap = {};
    items.forEach(item => {
        stockMap[item.sku] = item.quantity;
    });

    // Sum overall predicted demand
    const totalPredictedDemand = forecasts.reduce((acc, f) => acc + (f.predicted_demand || 0), 0);
    const criticalForecastsCount = forecasts.filter(f => {
        const currentStock = stockMap[f.sku] || 0;
        return currentStock < f.predicted_demand;
    }).length;

    // Populate Top Forecasting Highlights
    if (headerCard) {
        headerCard.innerHTML = `
            <div class="stat-card">
                <div class="stat-icon blue"><i class="ti ti-trending-up"></i></div>
                <div class="stat-data">
                    <h3>7-DAY PREDICTED DEMAND</h3>
                    <p>${totalPredictedDemand} units</p>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-icon red"><i class="ti ti-alert-triangle"></i></div>
                <div class="stat-data">
                    <h3>DEFICIT RISK SKUS</h3>
                    <p>${criticalForecastsCount}</p>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-icon purple"><i class="ti ti-stars"></i></div>
                <div class="stat-data">
                    <h3>ALGORITHM MODEL</h3>
                    <p style="font-size: 13px; font-weight:600; margin-top:6px; color: var(--primary);">Holt-Winters Predictor</p>
                </div>
            </div>
        `;
    }

    // Prepare chart datasets for top 5 forecast SKUs
    const topForecasts = [...forecasts]
        .sort((a, b) => b.predicted_demand - a.predicted_demand)
        .slice(0, 5);

    const labels = topForecasts.map(f => f.sku);
    const currentStockData = topForecasts.map(f => stockMap[f.sku] || 0);
    const predictedDemandData = topForecasts.map(f => f.predicted_demand || 0);

    // Draw Demand Projections Chart
    const ctx = document.getElementById("ai-forecasting-chart");
    if (ctx) {
        if (window.forecastingChartInstance) {
            window.forecastingChartInstance.destroy();
        }
        window.forecastingChartInstance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Current Stock Level',
                        data: currentStockData,
                        backgroundColor: '#4F6EF7',
                        borderRadius: 4
                    },
                    {
                        label: '7-Day Predicted Demand',
                        data: predictedDemandData,
                        backgroundColor: '#8B5CF6',
                        borderRadius: 4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: {
                            color: '#E2E5EE'
                        }
                    },
                    x: {
                        grid: {
                            display: false
                        }
                    }
                },
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            boxWidth: 12
                        }
                    }
                }
            }
        });
    }

    // Render detailed suggested schedules list
    let html = '';
    if (forecasts.length > 0) {
        html += forecasts.map(f => {
            const currentStock = stockMap[f.sku] || 0;
            const isDeficit = currentStock < f.predicted_demand;
            const borderStyle = isDeficit ? 'border-left: 4px solid var(--danger-text)' : 'border-left: 4px solid var(--success-text)';
            const statusIndicator = isDeficit 
                ? `<span class="status-pill critical" style="float: right;">Deficit Risk</span>` 
                : `<span class="status-pill active" style="float: right;">Safe Level</span>`;
            const suggestionMsg = isDeficit 
                ? `Currently facing an inventory deficit. Reorder at least <strong>${Math.max(10, f.predicted_demand - currentStock + 10)} units</strong> immediately to align with the demand curve.` 
                : `Current stock of <strong>${currentStock}</strong> is sufficient to fulfill forecasted sales demand of <strong>${f.predicted_demand}</strong> units.`;

            return `
                <div class="simple-card" style="${borderStyle}">
                    ${statusIndicator}
                    <h4 style="margin-bottom: 8px; display:flex; align-items:center; gap:6px;"><i class="ti ti-calendar-time"></i> SKU Projections: ${f.sku}</h4>
                    <p>Predicted Weekly Demand: <strong>${f.predicted_demand} units</strong></p>
                    <p>Current Runout Buffer: <strong>${f.predicted_demand > 0 ? (currentStock / (f.predicted_demand / 7)).toFixed(1) : '∞'} days</strong></p>
                    <p class="label-meta" style="margin-top:12px;">Replenishment Suggestion</p>
                    <p>${suggestionMsg}</p>
                </div>
            `;
        }).join('');
    }

    if (!html) {
        html = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">No demand forecasting data available for this profile yet.</p>';
    }
    container.innerHTML = html;
}

async function loadAIAnomalies() {
    const container = document.getElementById("ai-anomalies-container");
    if (!container) return;
    if (!CURRENT_INDUSTRY) {
        container.innerHTML = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">Select an industry to view anomalies.</p>';
        return;
    }

    container.innerHTML = "<p>Loading anomalies...</p>";
    const data = await apiFetch(`/ai/dashboard/${encodeURIComponent(CURRENT_INDUSTRY)}`);
    if (!data) {
        container.innerHTML = '<p class="label-meta" style="grid-column:1/-1;text-align:center;">Failed to load anomalies.</p>';
        return;
    }

    // Store all anomalies in a global window variable for filtering
    window.allAnomalies = data.anomalies || [];
    
    if (!window.resolvedAnomaliesList) {
        window.resolvedAnomaliesList = [];
    }
    
    const unresolvedList = window.allAnomalies.filter(a => !window.resolvedAnomaliesList.includes(a.sku));
    const resolvedList = window.allAnomalies.filter(a => window.resolvedAnomaliesList.includes(a.sku));

    const statTotal = document.getElementById("anomaly-stat-total");
    const statUnresolved = document.getElementById("anomaly-stat-unresolved");
    const statResolved = document.getElementById("anomaly-stat-resolved");

    if (statTotal) statTotal.textContent = window.allAnomalies.length;
    if (statUnresolved) statUnresolved.textContent = unresolvedList.length;
    if (statResolved) statResolved.textContent = resolvedList.length;

    renderAnomalies(unresolvedList, resolvedList);
}

function renderAnomalies(unresolved, resolved) {
    const container = document.getElementById("ai-anomalies-container");
    if (!container) return;

    let html = '';

    if (unresolved.length === 0 && resolved.length === 0) {
        container.innerHTML = '<p class="label-meta" style="text-align:center; padding: 32px 0;">No anomalies detected.</p>';
        return;
    }

    // Render unresolved first
    if (unresolved.length > 0) {
        html += `<h2 style="font-size: 15px; font-weight: 700; color: var(--text-primary); margin-top: 10px; margin-bottom: 5px;">Active Anomalies</h2>`;
        html += unresolved.map(a => {
            const severityColor = a.severity === 'high' ? 'var(--danger-text)' : a.severity === 'medium' ? 'var(--warning-text)' : 'var(--primary)';
            const bgClass = a.severity === 'high' ? 'critical' : 'low';
            
            return `
                <div class="simple-card" style="border-left: 5px solid ${severityColor}; padding: 24px; display: flex; flex-direction: column; gap: 14px; border: 0.5px solid var(--border-color); width: 100%; box-sizing: border-box;">
                    <div style="display: flex; justify-content: space-between; align-items: center; width: 100%; flex-wrap: wrap; gap: 12px;">
                        <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap;">
                            <h4 style="margin: 0; display:flex; align-items:center; gap:8px; font-weight:700; font-size: 16px; color: var(--text-primary);">
                                <i class="ti ti-alert-triangle" style="color: ${severityColor}; font-size: 20px;"></i> Anomaly on SKU: ${a.sku}
                            </h4>
                            <span class="status-pill ${bgClass}" style="border: none; font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 12px;">
                                ${a.severity.toUpperCase()}
                            </span>
                        </div>
                    </div>
                    <div style="display: flex; gap: 24px; font-size: 13px; color: var(--text-secondary);">
                        <span>Anomaly Type: <strong style="color: var(--text-primary); font-weight: 600;">${a.anomaly_type || 'Spike'}</strong></span>
                        <span>Anomaly Score: <strong style="color: var(--text-primary); font-weight: 600;">${a.score ? a.score.toFixed(2) : '0.80'}</strong></span>
                    </div>
                    <p style="margin: 0; font-size: 14px; color: var(--text-primary); font-style: italic; line-height: 1.5; background: #F8FAFC; padding: 14px; border-radius: 6px; border-left: 3px solid #E2E8F0; width: 100%; box-sizing: border-box;">
                        "${a.message}"
                    </p>
                    <div style="background: var(--primary-light); border-radius: 6px; padding: 12px; border: 1px solid rgba(79, 110, 247, 0.08); width: 100%; box-sizing: border-box;">
                        <p class="label-meta" style="margin-top:0; font-size:10px; font-weight:700; color: var(--primary); letter-spacing:0.8px; margin-bottom: 6px;">SUGGESTED MITIGATION</p>
                        <p style="margin: 0; font-size: 12.5px; line-height: 1.45; color: var(--text-secondary);">${a.suggested_action || 'Inspect manual transaction history and inventory logs.'}</p>
                    </div>
                </div>
            `;
        }).join('');
    }

    // Render resolved
    if (resolved.length > 0) {
        html += `<h2 style="font-size: 15px; font-weight: 700; color: var(--success-text); margin-top: 24px; margin-bottom: 5px;">Resolved History</h2>`;
        html += resolved.map(a => {
            return `
                <div class="simple-card" style="border-left: 5px solid var(--success-text); padding: 16px 24px; opacity: 0.8; border: 0.5px solid var(--border-color); width: 100%; box-sizing: border-box; display: flex; flex-direction: row; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px;">
                    <div style="display: flex; align-items: center; gap: 16px;">
                        <h4 style="margin: 0; display:flex; align-items:center; gap:8px; color: var(--success-text); text-decoration: line-through; font-weight:700; font-size: 15px;">
                            <i class="ti ti-circle-check" style="font-size: 18px;"></i> Resolved: ${a.sku}
                        </h4>
                        <span style="font-size: 13px; color: var(--text-muted);">Anomaly Type: <strong>${a.anomaly_type || 'Spike'}</strong></span>
                    </div>
                    <div style="display: flex; align-items: center; gap: 16px;">
                        <span style="font-size: 12.5px; color: var(--text-muted); font-style: italic;">This anomaly has been checked, validated, and resolved.</span>
                        <span class="status-pill active" style="background: var(--success-bg); color: var(--success-text); border: none; font-size:10px; font-weight: 700; padding: 2px 8px; border-radius: 12px;">
                            RESOLVED
                        </span>
                    </div>
                </div>
            `;
        }).join('');
    }

    container.innerHTML = html;
}

async function resolveAnomalyAction(sku) {
    showNotification(`Resolving anomaly for ${sku}...`, "info");
    const res = await apiFetch(`/ai/resolve-anomaly/${encodeURIComponent(sku)}`, {
        method: "POST"
    });
    if (res) {
        if (!window.resolvedAnomaliesList) {
            window.resolvedAnomaliesList = [];
        }
        window.resolvedAnomaliesList.push(sku);
        showNotification(`Successfully resolved anomaly for ${sku}!`, "success");
        await loadAIAnomalies();
    } else {
        showNotification(`Failed to resolve anomaly for ${sku}.`, "error");
    }
}

function filterAnomalies() {
    if (!window.allAnomalies) return;
    const unresolved = window.allAnomalies.filter(a => !window.resolvedAnomaliesList.includes(a.sku));
    const resolved = window.allAnomalies.filter(a => window.resolvedAnomaliesList.includes(a.sku));
    renderAnomalies(unresolved, resolved);
}

async function submitNLPQuery() {
    const input = document.getElementById("nlp-query-input");
    const summaryBox = document.getElementById("nlp-result-summary");
    if (!input || !summaryBox) return;
    
    const query = input.value.trim();
    if (!query) {
        summaryBox.style.display = "none";
        return;
    }
    
    showNotification("Processing AI Query...", "info");
    
    const data = await apiFetch("/ai/nlp-query", {
        method: "POST",
        body: JSON.stringify({ query: query })
    });
    
    if (!data) {
        showNotification("Failed to parse natural language query.", "error");
        return;
    }
    
    showNotification("AI Query processed successfully!", "success");
    
    // Update summary paragraph
    summaryBox.style.display = "block";
    let filtersHtml = Object.entries(data.filters).map(([k, v]) => `<strong>${k}</strong>: <code>${v}</code>`).join(", ") || "none";
    summaryBox.innerHTML = `
        <p style="margin: 0 0 6px 0; font-size:13px; font-weight:600; color: var(--primary);">
            <i class="ti ti-brain"></i> AI Parsing & Insights
        </p>
        <p style="margin: 0 0 8px 0; font-size:12px; line-height: 1.4;">
            <strong>Detected Filters:</strong> ${filtersHtml}<br>
            <strong>Database Query Hint (Educational SQL):</strong> <code style="background: #e2e5ee; padding: 2px 6px; border-radius: 4px; font-family:monospace; display:block; margin-top:6px; word-break: break-all;">${data.sql_hint}</code>
        </p>
        <p style="margin: 0; font-size:11px; color: var(--text-muted);">
            Returned <strong>${data.result.length} items</strong> matching query criteria.
        </p>
    `;
    
    // Update AI Assistant table with the results!
    const tableBody = document.querySelector("#ai-assistant-table tbody");
    if (tableBody) {
        if (data.result.length === 0) {
            tableBody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 24px; color: var(--text-muted);">No items matched your search query.</td></tr>';
            return;
        }
        
        tableBody.innerHTML = data.result.map(item => `
            <tr>
                <td>
                    <div style="font-weight: 600; color: var(--text-main);">${item.name}</div>
                    <div class="label-meta" style="font-size:11px; margin-top:2px;">SKU: ${item.sku}</div>
                </td>
                <td><span class="status-pill info" style="background: #e0e7ff; color: #4338ca; border: none; font-size: 11px;">${item.category || "General"}</span></td>
                <td>
                    <div style="font-weight: 700;">${item.quantity} units</div>
                </td>
                <td><span class="status-pill active" style="background: #f3f4f6; color: #374151; border: none; font-size:11px;">${item.industry.toUpperCase()}</span></td>
                <td>
                    <span class="status-pill ${item.quantity > 20 ? 'active' : item.quantity > 0 ? 'warning' : 'critical'}">
                        ${item.quantity > 20 ? 'In Stock' : item.quantity > 0 ? 'Low Stock' : 'Out of Stock'}
                    </span>
                </td>
                <td>
                    <button class="btn-text" onclick="viewItemDetail('${item.sku}')" style="padding: 4px 8px; font-size:12px; display:inline-flex; align-items:center; gap:4px; color: var(--primary);">
                        <i class="ti ti-eye"></i> Details
                    </button>
                </td>
            </tr>
        `).join('');
    }
}

async function loadConfigSuggestions() {
    const container = document.getElementById("ai-config-suggestions-container");
    if (!container) return;
    if (!CURRENT_INDUSTRY) {
        container.innerHTML = '<p class="label-meta" style="grid-column: 1/-1; text-align: center; margin: 0;">Select an industry profile to run config analysis.</p>';
        return;
    }

    container.innerHTML = "<p>Analyzing transactions, adjustments, and safety threshold rules...</p>";
    showNotification("Analyzing Industry Profile configurations...", "info");

    const data = await apiFetch("/ai/suggest-config", {
        method: "POST",
        body: JSON.stringify({ industry_name: CURRENT_INDUSTRY })
    });

    if (!data || !data.suggestions) {
        container.innerHTML = '<p class="label-meta" style="grid-column: 1/-1; text-align: center; margin: 0; color: var(--danger-text);">Failed to query configuration suggestion advisor.</p>';
        showNotification("Config analysis failed.", "error");
        return;
    }

    showNotification("Analysis completed successfully!", "success");

    if (data.suggestions.length === 0) {
        container.innerHTML = '<p class="label-meta" style="grid-column: 1/-1; text-align: center; margin: 0;">Configuration profile is fully optimal. No new config adjustments suggested.</p>';
        return;
    }

    container.innerHTML = data.suggestions.map(s => {
        const impactColor = s.impact === 'high' ? 'var(--danger-text)' : s.impact === 'medium' ? 'var(--warning-text)' : 'var(--primary)';
        const impactBg = s.impact === 'high' ? 'var(--danger-bg)' : s.impact === 'medium' ? 'var(--warning-bg)' : 'var(--primary-bg)';
        
        return `
            <div class="simple-card" style="border-left: 4px solid ${impactColor}; padding: 16px; display: flex; flex-direction: column; justify-content: space-between; border: 0.5px solid var(--border-color);">
                <div>
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                        <h4 style="margin: 0; font-size: 13px; font-weight:600; color: var(--text-main);">
                            Setting: <code>${s.setting}</code>
                        </h4>
                        <span class="status-pill" style="background: ${impactBg}; color: ${impactColor}; border: none; font-size: 10px; font-weight: 700; padding: 2px 6px;">
                            ${s.impact.toUpperCase()} IMPACT
                        </span>
                    </div>
                    <p style="margin: 6px 0; font-size:12px;">Current: <span style="text-decoration: line-through; color: var(--text-muted); font-weight:500;">${s.current_value}</span></p>
                    <p style="margin: 6px 0; font-size:12px;">Suggested: <span style="color: var(--success-text); font-weight:700;">${s.suggested_value}</span></p>
                    <p style="margin: 10px 0 0 0; font-size: 12px; line-height: 1.4; color: var(--text-secondary); font-style: italic;">
                        "${s.reason}"
                    </p>
                </div>
                <button class="btn-primary" onclick="applySuggestedConfig('${s.setting}', '${s.suggested_value}')" style="margin-top: 14px; padding: 6px 12px; font-size: 11px; display: flex; align-items: center; justify-content: center; gap: 4px; width: 100%;">
                    <i class="ti ti-circle-check"></i> Apply Suggestion
                </button>
            </div>
        `;
    }).join('');
}

async function applySuggestedConfig(setting, value) {
    showNotification(`Applying suggested setting: ${setting} = ${value}...`, "info");
    
    const getRes = await apiFetch(`/industries`);
    if (!getRes || !getRes.profiles) {
        showNotification("Failed to fetch industry profiles.", "error");
        return;
    }
    
    const profile = getRes.profiles.find(p => p.name === CURRENT_INDUSTRY);
    if (!profile) {
        showNotification("Industry profile not found.", "error");
        return;
    }
    
    // Update the setting
    let updatedPayload = { ...profile };
    if (setting === 'track_expiry') {
        updatedPayload.track_expiry = (value === 'True');
    } else if (setting === 'requires_approval') {
        updatedPayload.requires_approval = (value === 'True');
    } else if (setting === 'reorder_threshold') {
        updatedPayload.reorder_threshold = parseInt(value);
    }
    
    const putRes = await apiFetch(`/industries/${encodeURIComponent(CURRENT_INDUSTRY)}`, {
        method: "PUT",
        body: JSON.stringify(updatedPayload)
    });
    
    if (putRes) {
        showNotification(`Successfully updated configuration: ${setting} is now ${value}!`, "success");
        await loadConfigSuggestions();
        if (typeof loadIndustries === 'function') {
            await loadIndustries();
        }
    } else {
        showNotification(`Failed to apply configuration.`, "error");
    }
}

async function updateSidebarBadges() {
    const invBadge = document.getElementById("sidebar-inventory-badge");
    const txBadge = document.getElementById("sidebar-transactions-badge");
    
    if (invBadge) {
        const data = await apiFetch(`/items?industry=${encodeURIComponent(CURRENT_INDUSTRY)}`);
        if (data && data.items) {
            invBadge.textContent = data.items.length;
            invBadge.style.display = data.items.length > 0 ? "block" : "none";
        } else {
            invBadge.style.display = "none";
        }
    }
    if (txBadge) {
        const data = await apiFetch(`/transactions/history?industry_name=${encodeURIComponent(CURRENT_INDUSTRY)}`);
        if (data) {
            txBadge.textContent = data.length;
            txBadge.style.display = data.length > 0 ? "block" : "none";
        } else {
            txBadge.style.display = "none";
        }
    }
}

// ─── NEW VIEWS LOADERS ───

async function loadLocations() {
    const grid = document.getElementById("locations-grid");
    if (!grid) return;

    try {
        const data = await apiFetch("/locations");
        if (data && data.length > 0) {
            grid.innerHTML = data.map(loc => `
                <div class="simple-card" style="position: relative;">
                    <div style="position: absolute; top: 16px; right: 16px; display: flex; gap: 4px;">
                        <button class="btn-icon" style="color: var(--primary);" onclick="editLocation(${loc.id})" title="Edit Location"><i class="ti ti-edit"></i></button>
                        <button class="btn-icon" style="color: var(--danger-text);" onclick="deleteLocation(${loc.id})" title="Delete Location"><i class="ti ti-trash"></i></button>
                    </div>
                    <h4>${loc.name}</h4>
                    <p class="label-meta">Type: ${loc.type}</p>
                    <p>Address: ${loc.address || 'N/A'}</p>
                    <p>Capacity: ${loc.capacity || 'N/A'}</p>
                </div>
            `).join('');
        } else {
            grid.innerHTML = '<p class="label-meta">No locations configured.</p>';
        }
    } catch {
        grid.innerHTML = '<p class="label-meta">Could not load locations. Endpoints may need update.</p>';
    }
}

async function loadIndustriesConfig() {
    const grid = document.getElementById("industries-grid");
    if (!grid) return;

    const data = await apiFetch("/industries");
    if (data && data.length > 0) {
        grid.innerHTML = data.map(ind => `
            <div class="simple-card" style="position: relative;">
                <div style="position: absolute; top: 16px; right: 16px; display: flex; gap: 4px;">
                    <button class="btn-icon" style="color: var(--primary);" onclick="editIndustry(decodeURIComponent('${encodeURIComponent(ind.name)}'))" title="Edit Industry"><i class="ti ti-edit"></i></button>
                    <button class="btn-icon" style="color: var(--danger-text);" onclick="deleteIndustry(decodeURIComponent('${encodeURIComponent(ind.name)}'))" title="Delete Industry"><i class="ti ti-trash"></i></button>
                </div>
                <h4 style="text-transform:capitalize;">${ind.name}</h4>
                <p class="label-meta" style="margin-top:8px">Required Fields</p>
                <div style="display:flex;gap:4px;flex-wrap:wrap;margin:4px 0 12px;">
                    ${(ind.required_fields || []).map(f => `<span class="status-pill pending">${f}</span>`).join('')}
                </div>
                <p class="label-meta">Optional Fields</p>
                <div style="display:flex;gap:4px;flex-wrap:wrap;margin:4px 0;">
                    ${(ind.optional_fields || []).map(f => `<span class="status-pill info">${f}</span>`).join('')}
                </div>
            </div>
        `).join('');
    }
}

async function loadUsers() {
    const tbody = document.querySelector("#users-table tbody");
    if (!tbody) return;

    try {
        const data = await apiFetch("/users");
        if (data && data.length > 0) {
            tbody.innerHTML = data.map(u => `
                <tr>
                    <td><strong>${u.username}</strong></td>
                    <td><span class="status-pill ${u.role === 'admin' ? 'active' : 'info'}">${u.role.toUpperCase()}</span></td>
                    <td>${u.industry_name || 'All'}</td>
                    <td>
                        <div class="table-actions">
                            <button class="btn-icon" title="Edit Role"><i class="ti ti-shield-cog"></i></button>
                        </div>
                    </td>
                </tr>
            `).join('');
        }
    } catch {
        tbody.innerHTML = '<tr><td colspan="4">Could not load users. Must be admin.</td></tr>';
    }
}

async function viewItemDetail(sku) {
    switchView("item-detail");
    document.getElementById("detail-sku-header").textContent = `SKU: ${sku}`;

    const item = await apiFetch(`/items/${sku}`);
    if (!item) return;

    document.getElementById("detail-name-header").textContent = item.name;

    const content = document.getElementById("item-detail-content");
    content.innerHTML = `
        <div class="card" style="padding:24px;">
            <div style="display:flex; justify-content:space-between; margin-bottom:20px;">
                <div>
                    <p class="label-meta">Category</p>
                    <p>${item.category}</p>
                </div>
                <div>
                    <p class="label-meta">Industry</p>
                    <p style="text-transform:capitalize">${item.industry_name}</p>
                </div>
                <div>
                    <p class="label-meta">Current Stock</p>
                    <p style="font-size:20px;font-weight:600;">${item.quantity}</p>
                </div>
                <div style="display: flex; gap: 8px; align-items: flex-end;">
                    <button class="btn-primary" onclick="showTransactionModal('${item.sku}', 'IN')" style="background: #e8f5e9; color: #2e7d32; border: 1px solid #a5d6a7; padding: 6px 12px; width: auto;"><i class="ti ti-arrow-down"></i> Stock In</button>
                    <button class="btn-primary" onclick="showTransactionModal('${item.sku}', 'OUT')" style="background: #ffebee; color: #c62828; border: 1px solid #ffcdd2; padding: 6px 12px; width: auto;"><i class="ti ti-arrow-up"></i> Stock Out</button>
                </div>
            </div>
            <h3 class="card-title" style="margin:20px 0 10px;">Specific Attributes</h3>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px;">
                ${Object.entries(item.attributes || {}).map(([k, v]) => {
                    const isPrice = k.toLowerCase() === 'price';
                    const displayValue = isPrice ? `₱${parseFloat(v || 0).toFixed(2)}` : v;
                    return `
                    <div style="background:var(--page-bg); padding:10px; border-radius:var(--radius-btn);">
                        <span class="label-meta" style="display:block;margin-bottom:4px;">${k}</span>
                        <span style="font-weight:500;">${displayValue}</span>
                    </div>
                    `;
                }).join('')}
            </div>
            </div>
        </div>
    `;
}

// ─── Modal Functions ───────────────────────────────────────
async function showTransactionModal(sku, type) {
    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    container.innerHTML = `
        <h2>${type === 'IN' ? 'Stock In' : 'Stock Out'} - ${sku}</h2>
        <form id="transaction-form">
            <div class="input-group">
                <label>Quantity to ${type === 'IN' ? 'Add' : 'Remove'}</label>
                <input type="number" id="tx-qty" min="1" required>
            </div>
            <div class="input-group">
                <label>Reason / Notes</label>
                <input type="text" id="tx-reason" placeholder="Optional notes">
            </div>
            <button type="submit" class="btn-primary" style="margin-top:20px; background: ${type === 'IN' ? '#2e7d32' : '#c62828'}">
                Confirm ${type === 'IN' ? 'Stock In' : 'Stock Out'}
            </button>
        </form>
    `;
    
    document.getElementById("transaction-form").onsubmit = async (e) => {
        e.preventDefault();
        const qty = parseInt(document.getElementById("tx-qty").value);
        const reason = document.getElementById("tx-reason").value;
        const change = type === 'IN' ? qty : -qty;
        
        const payload = {
            item_sku: sku,
            transaction_type: type,
            change: change,
            reason: reason || null
        };
        
        const res = await fetch(`${API_BASE}/transactions`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        
        if (res.ok) {
            closeModal();
            viewItemDetail(sku);
            loadDashboard();
        } else {
            const err = await res.json();
            alert("Error: " + (err.detail || err.message || "Failed to process transaction"));
        }
    };
}

async function showAddItemModal() {
    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    container.innerHTML = "<p>Loading form...</p>";

    let industries = await apiFetch("/industries");
    if (!industries || industries.length === 0) {
        container.innerHTML = "<p>No industries found. Please add an industry first.</p>";
        return;
    }

    if (CURRENT_USER && CURRENT_USER.role === 'store_clerk') {
        industries = industries.filter(ind => ind.name === 'retail');
    }

    const defaultIndustry = CURRENT_INDUSTRY || industries[0].name;

    const renderFields = async (industryName) => {
        const profile = await apiFetch(`/industries/${encodeURIComponent(industryName)}`);
        if (!profile) return "";
        const allFields = [...(profile.required_fields || []), ...(profile.optional_fields || [])];
        const extraFields = allFields.filter(f => !["sku", "name", "category"].includes(f));
        if (extraFields.length === 0) return "";
        return `
            <div style="margin:16px 0; border-top:1px solid var(--border-default); padding-top:16px;">
                <p class="label-meta" style="margin-bottom:12px;">INDUSTRY ATTRIBUTES</p>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
                ${extraFields.map(f => {
                    const isPrice = f.toLowerCase() === 'price';
                    return `
                    <div class="input-group" style="margin:0">
                        <label>${isPrice ? 'Price (₱)' : f}</label>
                        <input type="${isPrice ? 'number' : 'text'}" 
                               step="${isPrice ? 'any' : ''}" 
                               min="${isPrice ? '0' : ''}" 
                               class="dynamic-attr" 
                               data-field="${f}" 
                               ${profile.required_fields.includes(f) ? 'required' : ''}>
                    </div>
                    `;
                }).join('')}
                </div>
            </div>`;
    };

    const initialFields = await renderFields(defaultIndustry);

    container.innerHTML = `
        <h2>Add New Item</h2>
        <form id="add-item-form">
            <div class="input-group"><label>Industry</label>
                <select id="new-industry" required>
                    ${industries.map(ind => `<option value="${ind.name}" ${ind.name === defaultIndustry ? 'selected' : ''}>${ind.name.charAt(0).toUpperCase() + ind.name.slice(1)}</option>`).join('')}
                </select>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
                <div class="input-group" style="margin:0"><label>SKU</label><input type="text" id="new-sku" required></div>
                <div class="input-group" style="margin:0"><label>Category</label><input type="text" id="new-category" required></div>
            </div>
            <div class="input-group" style="margin-top:12px"><label>Item Name</label><input type="text" id="new-name" required></div>
            <div class="input-group"><label>Initial Stock</label><input type="number" id="new-qty" value="0"></div>
            <div id="dynamic-fields-container">${initialFields}</div>
            <button type="submit" class="btn-primary" style="margin-top:20px">Create Item</button>
        </form>
    `;

    // Reload dynamic fields when industry changes
    document.getElementById("new-industry").onchange = async (e) => {
        const fieldsContainer = document.getElementById("dynamic-fields-container");
        fieldsContainer.innerHTML = "<p class='label-meta'>Loading attributes...</p>";
        fieldsContainer.innerHTML = await renderFields(e.target.value);
    };

    document.getElementById("add-item-form").onsubmit = handleAddItem;
}

async function handleAddItem(e) {
    e.preventDefault();
    const attrs = {};
    document.querySelectorAll(".dynamic-attr").forEach(i => attrs[i.dataset.field] = i.value);
    const qtyVal = parseInt(document.getElementById("new-qty").value);
    const selectedIndustry = document.getElementById("new-industry").value;
    const payload = {
        sku: document.getElementById("new-sku").value,
        name: document.getElementById("new-name").value,
        category: document.getElementById("new-category").value,
        quantity: isNaN(qtyVal) ? 0 : qtyVal,
        industry_name: selectedIndustry,
        attributes: attrs
    };
    const response = await fetch(`${API_BASE}/items`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    if (response.ok) {
        closeModal();
        loadFullInventory();
    } else {
        const err = await response.json();
        alert("Error: " + (err.detail || err.message || "Failed to add item"));
    }
}

function closeModal() { document.getElementById("modal-container").classList.remove("active"); }

async function editItem(sku) {
    const item = await apiFetch(`/items/${sku}`);
    if (!item) return;

    const profile = await apiFetch(`/industries/${encodeURIComponent(item.industry_name)}`);
    if (!profile) return;

    const industries = await apiFetch("/industries");

    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");

    const allFields = [...(profile.required_fields || []), ...(profile.optional_fields || [])];
    const extraFields = allFields.filter(f => !["sku", "name", "category"].includes(f));

    container.innerHTML = `
        <h2>Edit Item</h2>
        <form id="edit-item-form">
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
                <div class="input-group" style="margin:0"><label>SKU</label><input type="text" id="edit-sku" value="${item.sku}" required readonly style="background:#F4F6FB"></div>
                <div class="input-group" style="margin:0"><label>Category</label><input type="text" id="edit-category" value="${item.category || ''}" required></div>
            </div>
            <div class="input-group" style="margin-top:12px"><label>Item Name</label><input type="text" id="edit-name" value="${item.name}" required></div>
            
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px;">
                <div class="input-group" style="margin:0">
                    <label>Industry</label>
                    <select id="edit-industry" required>
                        ${industries ? industries.map(ind => `<option value="${ind.name}" ${ind.name === item.industry_name ? 'selected' : ''}>${ind.name.charAt(0).toUpperCase() + ind.name.slice(1)}</option>`).join('') : ''}
                    </select>
                </div>
                <div class="input-group" style="margin:0"><label>Stock</label><input type="number" id="edit-qty" value="${item.quantity}"></div>
            </div>

            <div style="margin:16px 0; border-top:1px solid var(--border-default); padding-top:16px;">
                <p class="label-meta" style="margin-bottom:12px;">INDUSTRY ATTRIBUTES</p>
                <div id="edit-dynamic-fields" style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
                    ${extraFields.map(f => {
                        const isPrice = f.toLowerCase() === 'price';
                        return `
                        <div class="input-group" style="margin:0">
                            <label>${isPrice ? 'Price (₱)' : f}</label>
                            <input type="${isPrice ? 'number' : 'text'}" 
                                   step="${isPrice ? 'any' : ''}" 
                                   min="${isPrice ? '0' : ''}" 
                                   class="dynamic-attr-edit" 
                                   data-field="${f}" 
                                   value="${item.attributes[f] || ''}" 
                                   ${profile.required_fields.includes(f) ? 'required' : ''}>
                        </div>
                        `;
                    }).join('')}
                </div>
            </div>
            <button type="submit" class="btn-primary" style="margin-top:20px">Update Item</button>
        </form>
    `;

    document.getElementById("edit-industry").onchange = async (e) => {
        const newInd = e.target.value;
        const newProf = await apiFetch(`/industries/${newInd}`);
        if (!newProf) return;
        const newAll = [...(newProf.required_fields || []), ...(newProf.optional_fields || [])];
        const newExtra = newAll.filter(f => !["sku", "name", "category"].includes(f));
        document.getElementById("edit-dynamic-fields").innerHTML = newExtra.map(f => {
            const isPrice = f.toLowerCase() === 'price';
            return `
            <div class="input-group" style="margin:0">
                <label>${isPrice ? 'Price (₱)' : f}</label>
                <input type="${isPrice ? 'number' : 'text'}" 
                       step="${isPrice ? 'any' : ''}" 
                       min="${isPrice ? '0' : ''}" 
                       class="dynamic-attr-edit" 
                       data-field="${f}" 
                       value="${item.attributes[f] || ''}" 
                       ${newProf.required_fields.includes(f) ? 'required' : ''}>
            </div>
            `;
        }).join('');
    };

    document.getElementById("edit-item-form").onsubmit = async (e) => {
        e.preventDefault();
        const attrs = {};
        document.querySelectorAll(".dynamic-attr-edit").forEach(i => attrs[i.dataset.field] = i.value);

        const qtyVal = parseInt(document.getElementById("edit-qty").value);
        const payload = {
            sku: document.getElementById("edit-sku").value,
            name: document.getElementById("edit-name").value,
            category: document.getElementById("edit-category").value,
            industry_name: document.getElementById("edit-industry").value,
            quantity: isNaN(qtyVal) ? 0 : qtyVal,
            attributes: attrs
        };

        const response = await fetch(`${API_BASE}/items/${sku}`, {
            method: "PUT",
            headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (response.ok) {
            closeModal();
            loadFullInventory();
            loadDashboard();
        } else {
            const err = await response.json();
            alert("Error: " + (err.detail || err.message || "Failed to update item"));
        }
    };
}

async function deleteItem(sku) {
    if (!confirm(`Are you sure you want to delete ${sku}?`)) return;

    const response = await fetch(`${API_BASE}/items/${sku}`, {
        method: "DELETE",
        headers: { "Authorization": `Bearer ${TOKEN}` }
    });

    if (response.ok) {
        loadFullInventory();
        loadDashboard();
    } else {
        const err = await response.json();
        alert("Error: " + (err.detail || err.message || "Failed to delete item"));
    }
}

async function viewAIDetails(sku) {
    showNotification("Generating deep analysis...", "info");
    const data = await apiFetch(`/ai/reorder/${sku}`);
    if (!data) {
        showNotification("Failed to fetch AI analytics.", "error");
        return;
    }

    const forecast = data.demand_forecast;

    document.getElementById("modal-content").innerHTML = `
        <h2>Deep AI Report: ${sku}</h2>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 20px;">
            <div class="card" style="padding: 16px; background: var(--ai-accent-bg); border: 1px solid var(--border-color); box-shadow: none;">
                <h3 style="color: var(--primary); margin: 0 0 10px 0; font-size: 14px;"><i class="ti ti-chart-bar"></i> Forecast (${forecast.days} Days)</h3>
                <p style="margin:4px 0; font-size:13px;">Predicted Demand: <strong style="font-size: 16px;">${forecast.predicted_demand}</strong></p>
                <p style="margin:4px 0; font-size:13px;">Confidence Level: <strong>${forecast.confidence}</strong></p>
                <p style="margin:4px 0; font-size:13px;">Data Points Used: <strong>${forecast.data_points_used}</strong></p>
            </div>
            <div class="card" style="padding: 16px; background: #fff5f5; border: 1px solid #ffe3e3; box-shadow: none;">
                <h3 style="color: #c92a2a; margin: 0 0 10px 0; font-size: 14px;"><i class="ti ti-alert-triangle"></i> Reorder Strategy</h3>
                <p style="margin:4px 0; font-size:13px;">Recommended Action: <strong style="font-size: 14px; text-transform: uppercase;">${data.action}</strong></p>
                <p style="margin:4px 0; font-size:13px;">Recommended Qty: <strong>${data.recommended_qty}</strong></p>
                <p style="margin:4px 0; font-size:13px;">Urgency: <strong>${data.reorder_urgency.toUpperCase()}</strong></p>
                <p style="margin:4px 0; font-size:13px;">Days until Stockout: <strong>${data.days_until_stockout.toFixed(1)}</strong></p>
            </div>
        </div>
        <div style="margin-top: 16px; background: var(--background-secondary); padding: 16px; border-radius: var(--radius-card); border-left: 4px solid var(--primary);">
            <p style="margin: 0 0 8px 0; font-weight: 600; font-size: 13px;">AI Justification</p>
            <p style="margin: 0; font-size: 13px; line-height: 1.5; color: var(--text-secondary);">${data.reason}</p>
        </div>
    `;
    document.getElementById("modal-container").classList.add("active");
}
// --- Locations CRUD ---
async function showAddLocationModal() {
    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    container.innerHTML = `
        <h2>Add Warehouse</h2>
        <form id="add-location-form">
            <div class="input-group"><label>Warehouse Name</label><input type="text" id="loc-name" required></div>
            <div class="input-group"><label>Type</label>
                <select id="loc-type" required>
                    <option value="warehouse">Warehouse</option>
                    <option value="zone">Zone</option>
                    <option value="bin">Bin</option>
                </select>
            </div>
            <div class="input-group"><label>Address</label><input type="text" id="loc-address"></div>
            <div class="input-group"><label>Capacity</label><input type="number" id="loc-capacity"></div>
            <div class="input-group"><label>Industry ID</label><input type="number" id="loc-industry-id" value="1" required></div>
            <button type="submit" class="btn-primary" style="margin-top:20px">Save Warehouse</button>
        </form>
    `;
    document.getElementById("add-location-form").onsubmit = async (e) => {
        e.preventDefault();
        const payload = {
            name: document.getElementById("loc-name").value,
            type: document.getElementById("loc-type").value,
            address: document.getElementById("loc-address").value || null,
            capacity: parseInt(document.getElementById("loc-capacity").value) || null,
            industry_id: parseInt(document.getElementById("loc-industry-id").value) || 1
        };
        const res = await fetch(`${API_BASE}/locations`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) { closeModal(); loadLocations(); }
        else alert("Error adding location");
    };
}

async function editLocation(id) {
    const loc = await apiFetch(`/locations/${id}`);
    if (!loc) return;

    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    container.innerHTML = `
        <h2>Edit Warehouse</h2>
        <form id="edit-location-form">
            <div class="input-group"><label>Warehouse Name</label><input type="text" id="edit-loc-name" value="${loc.name}" required></div>
            <div class="input-group"><label>Type</label>
                <select id="edit-loc-type" required>
                    <option value="warehouse" ${loc.type === 'warehouse' ? 'selected' : ''}>Warehouse</option>
                    <option value="zone" ${loc.type === 'zone' ? 'selected' : ''}>Zone</option>
                    <option value="bin" ${loc.type === 'bin' ? 'selected' : ''}>Bin</option>
                </select>
            </div>
            <div class="input-group"><label>Address</label><input type="text" id="edit-loc-address" value="${loc.address || ''}"></div>
            <div class="input-group"><label>Capacity</label><input type="number" id="edit-loc-capacity" value="${loc.capacity || ''}"></div>
            <div class="input-group"><label>Industry ID</label><input type="number" id="edit-loc-industry-id" value="${loc.industry_id || 1}" required></div>
            <button type="submit" class="btn-primary" style="margin-top:20px">Update Warehouse</button>
        </form>
    `;
    document.getElementById("edit-location-form").onsubmit = async (e) => {
        e.preventDefault();
        const payload = {
            name: document.getElementById("edit-loc-name").value,
            type: document.getElementById("edit-loc-type").value,
            address: document.getElementById("edit-loc-address").value || null,
            capacity: parseInt(document.getElementById("edit-loc-capacity").value) || null,
            industry_id: parseInt(document.getElementById("edit-loc-industry-id").value) || 1
        };
        const res = await fetch(`${API_BASE}/locations/${id}`, {
            method: "PUT",
            headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) { closeModal(); loadLocations(); }
        else alert("Error updating location");
    };
}

async function deleteLocation(id) {
    if (!confirm("Delete location?")) return;
    const res = await fetch(`${API_BASE}/locations/${id}`, { method: "DELETE", headers: { "Authorization": `Bearer ${TOKEN}` } });
    if (res.ok) loadLocations();
    else alert("Failed to delete location");
}

// --- Industries CRUD ---
async function showAddIndustryModal() {
    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    container.innerHTML = `
        <h2>Add Industry Profile</h2>
        <form id="add-industry-form">
            <div class="input-group"><label>Industry Name</label><input type="text" id="ind-name" required></div>
            <div class="input-group"><label>Required Fields (comma separated)</label><input type="text" id="ind-req"></div>
            <div class="input-group"><label>Optional Fields (comma separated)</label><input type="text" id="ind-opt"></div>
            <button type="submit" class="btn-primary" style="margin-top:20px">Save Industry</button>
        </form>
    `;
    document.getElementById("add-industry-form").onsubmit = async (e) => {
        e.preventDefault();
        const reqStr = document.getElementById("ind-req").value;
        const optStr = document.getElementById("ind-opt").value;
        const payload = {
            name: document.getElementById("ind-name").value,
            required_fields: reqStr ? reqStr.split(",").map(s => s.trim()).filter(s => s) : [],
            optional_fields: optStr ? optStr.split(",").map(s => s.trim()).filter(s => s) : []
        };
        const res = await fetch(`${API_BASE}/industries`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) { closeModal(); loadIndustriesConfig(); loadIndustries(); }
        else {
            const err = await res.json();
            alert("Error: " + (err.detail || "Failed to add industry"));
        }
    };
}

async function editIndustry(name) {
    const encodedName = encodeURIComponent(name);
    const ind = await apiFetch(`/industries/${encodedName}`);
    if (!ind) return;

    document.getElementById("modal-container").classList.add("active");
    const container = document.getElementById("modal-content");
    container.innerHTML = `
        <h2>Edit Industry Profile</h2>
        <form id="edit-industry-form">
            <div class="input-group"><label>Industry Name</label><input type="text" id="edit-ind-name" value="${ind.name}" required></div>
            <div class="input-group"><label>Required Fields (comma separated)</label><input type="text" id="edit-ind-req" value="${(ind.required_fields || []).join(', ')}"></div>
            <div class="input-group"><label>Optional Fields (comma separated)</label><input type="text" id="edit-ind-opt" value="${(ind.optional_fields || []).join(', ')}"></div>
            <button type="submit" class="btn-primary" style="margin-top:20px">Update Industry</button>
        </form>
    `;
    document.getElementById("edit-industry-form").onsubmit = async (e) => {
        e.preventDefault();
        const reqStr = document.getElementById("edit-ind-req").value;
        const optStr = document.getElementById("edit-ind-opt").value;
        const payload = {
            name: document.getElementById("edit-ind-name").value,
            required_fields: reqStr ? reqStr.split(",").map(s => s.trim()).filter(s => s) : [],
            optional_fields: optStr ? optStr.split(",").map(s => s.trim()).filter(s => s) : []
        };
        const res = await fetch(`${API_BASE}/industries/${encodedName}`, {
            method: "PUT",
            headers: { "Authorization": `Bearer ${TOKEN}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) { closeModal(); loadIndustriesConfig(); loadIndustries(); }
        else {
            const err = await res.json();
            alert("Error: " + (err.detail || "Failed to update industry"));
        }
    };
}

async function deleteIndustry(name) {
    if (!confirm(`Delete industry ${name}?`)) return;
    const encodedName = encodeURIComponent(name);
    const res = await fetch(`${API_BASE}/industries/${encodedName}`, { method: "DELETE", headers: { "Authorization": `Bearer ${TOKEN}` } });
    if (res.ok) { loadIndustriesConfig(); loadIndustries(); }
    else alert("Failed to delete industry");
}

// Global Expose
window.switchView = switchView;
window.showAddItemModal = showAddItemModal;
window.editItem = editItem;
window.deleteItem = deleteItem;
window.viewItemDetail = viewItemDetail;
window.viewAIDetails = viewAIDetails;
window.closeModal = closeModal;
window.loadDashboard = loadDashboard;
window.showAddLocationModal = showAddLocationModal;
window.editLocation = editLocation;
window.deleteLocation = deleteLocation;
window.showAddIndustryModal = showAddIndustryModal;
window.editIndustry = editIndustry;
window.deleteIndustry = deleteIndustry;
