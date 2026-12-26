import { ref, reactive, computed, onMounted } from "../vendor/vue.esm-browser.prod.js";
import { api, session, navigate, formatDate } from "./core.js";

const LIMIT_LABELS = { websites: "Websites", databases: "Databases", mailboxes: "Mailboxes", users: "Client accounts" };
const ROLE_NAMES = { admin: "Administrator", reseller: "Reseller", user: "Client" };

function limitText(value) {
  return value === null || value === undefined ? "Unlimited" : String(value);
}

function usageText(used, limit) {
  return limit === null || limit === undefined ? `${used}` : `${used} of ${limit}`;
}

async function copy(text, flag) {
  try {
    await navigator.clipboard.writeText(text);
    flag.value = true;
    setTimeout(() => (flag.value = false), 1500);
  } catch {
    // selectable anyway
  }
}

const PasswordCard = {
  props: ["username", "password"],
  emits: ["close"],
  setup(props) {
    const copied = ref(false);
    return { copied, copyIt: () => copy(props.password, copied) };
  },
  template: `
    <section class="panel credentials" role="status">
      <h2>Password for {{ username }}</h2>
      <p class="muted">Copy it now and give it to them: Tela doesn't keep it. They can change it under Account.</p>
      <dl class="credential-list">
        <div><dt>User name</dt><dd><code>{{ username }}</code></dd></div>
        <div><dt>Password</dt><dd><code class="secret">{{ password }}</code>
          <button class="button button-quiet" type="button" @click="copyIt">{{ copied ? "Copied" : "Copy" }}</button></dd></div>
      </dl>
      <div class="actions"><button class="button button-secondary" type="button" @click="$emit('close')">Done</button></div>
    </section>
  `,
};

// ---------------------------------------------------------------------------
// Packages
// ---------------------------------------------------------------------------

function blankPackage() {
  return { name: "", limits: { websites: null, databases: null, mailboxes: null, users: null } };
}

const PackagesPanel = {
  props: ["packages", "isAdmin"],
  emits: ["changed"],
  setup(props, { emit }) {
    const editing = ref(null); // null, "new" or a package
    const form = reactive(blankPackage());
    const error = ref("");
    const busy = ref(false);
    const confirmDelete = ref(null);
    const kinds = computed(() => (props.isAdmin ? ["websites", "databases", "mailboxes", "users"] : ["websites", "databases", "mailboxes"]));

    function open(pkg) {
      error.value = "";
      editing.value = pkg || "new";
      const source = pkg || blankPackage();
      form.name = source.name;
      form.limits = { ...source.limits };
    }

    async function save() {
      busy.value = true;
      error.value = "";
      const limits = {};
      for (const k of Object.keys(form.limits)) {
        const v = form.limits[k];
        limits[k] = v === "" || v === null || v === undefined ? null : Number(v);
      }
      try {
        if (editing.value === "new") await api("/api/packages", { method: "POST", body: { name: form.name, limits } });
        else await api(`/api/packages/${editing.value.id}`, { method: "PATCH", body: { name: form.name, limits } });
        editing.value = null;
        emit("changed");
      } catch (err) {
        error.value = err.message;
      } finally {
        busy.value = false;
      }
    }

    async function remove(pkg) {
      busy.value = true;
      error.value = "";
      try {
        await api(`/api/packages/${pkg.id}`, { method: "DELETE" });
        confirmDelete.value = null;
        emit("changed");
      } catch (err) {
        error.value = err.message;
      } finally {
        busy.value = false;
      }
    }

    return { editing, form, error, busy, confirmDelete, kinds, open, save, remove, LIMIT_LABELS, limitText };
  },
  template: `
    <p v-if="error && !editing" class="alert" role="alert">{{ error }}</p>
    <form v-if="editing" class="panel form-panel package-form" @submit.prevent="save">
      <h2>{{ editing === "new" ? "New package" : "Edit " + editing.name }}</h2>
      <p v-if="error" class="alert" role="alert">{{ error }}</p>
      <div class="field">
        <label for="pkg-name">Name</label>
        <input id="pkg-name" v-model.trim="form.name" placeholder="Starter, Business…" required>
      </div>
      <div class="form-grid limits-grid">
        <div class="field" v-for="k in kinds" :key="k">
          <label :for="'pkg-' + k">{{ LIMIT_LABELS[k] }}</label>
          <input :id="'pkg-' + k" v-model="form.limits[k]" type="number" min="0" placeholder="Unlimited">
        </div>
      </div>
      <p class="muted hint">Leave a field empty for no limit.<template v-if="isAdmin"> Client accounts only matter for resellers: their package counts their own websites and their clients' together.</template></p>
      <div class="actions">
        <button class="button" type="submit" :disabled="busy || !form.name">{{ busy ? "Saving…" : "Save package" }}</button>
        <button class="button button-quiet" type="button" @click="editing = null">Cancel</button>
      </div>
    </form>

    <section v-if="!packages.length && !editing" class="panel empty">
      <h2>No packages yet</h2>
      <p>A package sets how many websites, databases and mailboxes an account may have.</p>
      <button class="button" type="button" @click="open(null)">Make a package</button>
    </section>
    <section v-else-if="packages.length" class="panel table-panel">
      <div class="table-head">
        <h2 class="table-title">Packages</h2>
        <button v-if="!editing" class="button button-secondary button-small" type="button" @click="open(null)">New package</button>
      </div>
      <table class="table db-table">
        <thead><tr><th scope="col">Package</th><th scope="col" v-for="k in kinds" :key="k">{{ LIMIT_LABELS[k] }}</th><th scope="col">Accounts</th><th scope="col"><span class="visually-hidden">Actions</span></th></tr></thead>
        <tbody>
          <tr v-for="p in packages" :key="p.id" class="static-row">
            <td class="db-name">{{ p.name }}</td>
            <td v-for="k in kinds" :key="k">{{ limitText(p.limits[k]) }}</td>
            <td>{{ p.users }}</td>
            <td class="row-actions">
              <template v-if="confirmDelete === p.id">
                <button class="button button-danger button-small" type="button" :disabled="busy" @click="remove(p)">Delete</button>
                <button class="button button-quiet" type="button" @click="confirmDelete = null">Cancel</button>
              </template>
              <template v-else>
                <button class="button button-quiet" type="button" @click="open(p)">Edit</button>
                <button class="button button-quiet danger-text" type="button" @click="confirmDelete = p.id">Delete</button>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  `,
};

// ---------------------------------------------------------------------------
// Accounts
// ---------------------------------------------------------------------------

export const UsersView = {
  components: { PackagesPanel, PasswordCard },
  setup() {
    const users = ref(null);
    const packages = ref([]);
    const resellerPackages = ref([]);
    const tab = ref("accounts");
    const error = ref("");
    const notice = ref("");
    const busy = ref(false);
    const adding = ref(false);
    const form = reactive({ username: "", email: "", role: "user", parent_id: null, package_id: null });
    const formError = ref("");
    const card = ref(null);
    const editing = ref(null);
    const edit = reactive({ email: "", package_id: null, role: "user" });
    const confirmDelete = ref(null);
    const isAdmin = computed(() => session.user?.role === "admin");
    const resellers = computed(() => (users.value || []).filter((u) => u.role === "reseller"));

    async function load() {
      try {
        const [u, p] = await Promise.all([api("/api/users"), api("/api/packages")]);
        users.value = u.users;
        packages.value = p.packages;
        resellerPackages.value = p.reseller_packages || [];
        error.value = "";
      } catch (err) {
        error.value = err.message;
      }
    }

    // A reseller's client gets one of that reseller's packages, everyone else one
    // of the administrators'.
    function packagesFor(role, parentId) {
      if (role === "admin") return [];
      if (!isAdmin.value) return packages.value;
      if (parentId) return resellerPackages.value.filter((p) => p.owner_id === parentId);
      return packages.value;
    }

    function openForm() {
      adding.value = true;
      formError.value = "";
      Object.assign(form, { username: "", email: "", role: "user", parent_id: null, package_id: packages.value[0]?.id ?? null });
    }

    async function create() {
      busy.value = true;
      formError.value = "";
      try {
        const body = { username: form.username, email: form.email || null, role: form.role,
          parent_id: form.role === "user" ? form.parent_id : null,
          package_id: form.role === "admin" ? null : form.package_id };
        const result = await api("/api/users", { method: "POST", body });
        adding.value = false;
        card.value = { username: result.username, password: result.password };
        await load();
      } catch (err) {
        formError.value = err.message;
      } finally {
        busy.value = false;
      }
    }

    function openEdit(u) {
      editing.value = u.id;
      error.value = notice.value = "";
      Object.assign(edit, { email: u.email || "", package_id: u.package ? u.package.id : null, role: u.role });
    }

    async function act(fn) {
      busy.value = true;
      error.value = notice.value = "";
      try {
        await fn();
        await load();
      } catch (err) {
        error.value = err.message;
      } finally {
        busy.value = false;
      }
    }

    const saveEdit = (u) => act(async () => {
      const body = { email: edit.email };
      if (edit.package_id === null) body.clear_package = true;
      else body.package_id = edit.package_id;
      if (isAdmin.value && edit.role !== u.role) body.role = edit.role;
      await api(`/api/users/${u.id}`, { method: "PATCH", body });
      editing.value = null;
      notice.value = `${u.username} saved.`;
    });

    const resetPassword = (u) => act(async () => {
      const r = await api(`/api/users/${u.id}`, { method: "PATCH", body: { new_password: true } });
      card.value = { username: u.username, password: r.password };
    });

    const suspend = (u, suspended) => act(async () => {
      await api(`/api/users/${u.id}/suspend`, { method: "POST", body: { suspended } });
      notice.value = suspended
        ? `${u.username} is suspended: they can't sign in and their websites show a "suspended" page.`
        : `${u.username} is active again.`;
    });

    const remove = (u) => act(async () => {
      await api(`/api/users/${u.id}`, { method: "DELETE" });
      confirmDelete.value = null;
      notice.value = `${u.username} deleted.`;
    });

    async function impersonate(u) {
      busy.value = true;
      error.value = "";
      try {
        const r = await api(`/api/users/${u.id}/impersonate`, { method: "POST" });
        session.user = r.user;
        session.csrf = r.csrf;
        const me = await api("/api/auth/me");
        session.impersonator = me.impersonator;
        navigate("/");
      } catch (err) {
        error.value = err.message;
      } finally {
        busy.value = false;
      }
    }

    onMounted(load);
    return {
      users, packages, tab, error, notice, busy, adding, form, formError, card, editing, edit,
      confirmDelete, isAdmin, resellers, packagesFor, openForm, create, openEdit, saveEdit,
      resetPassword, suspend, remove, impersonate, load, usageText, formatDate, ROLE_NAMES, session,
    };
  },
  template: `
    <header class="page-head">
      <h1>{{ isAdmin ? "Users" : "Clients" }}</h1>
      <div class="actions" v-if="users && tab === 'accounts' && !adding">
        <button class="button" type="button" @click="openForm">{{ isAdmin ? "Add user" : "Add client" }}</button>
      </div>
    </header>
    <div class="tabs" role="tablist">
      <button role="tab" type="button" :aria-selected="tab === 'accounts'" @click="tab = 'accounts'">Accounts</button>
      <button role="tab" type="button" :aria-selected="tab === 'packages'" @click="tab = 'packages'">Packages</button>
    </div>

    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice" role="status">{{ notice }}</p>
    <p v-if="!users && !error" class="loading">Loading…</p>

    <PasswordCard v-if="card" :username="card.username" :password="card.password" @close="card = null" />

    <template v-if="users && tab === 'accounts'">
      <form v-if="adding" class="panel form-panel" @submit.prevent="create">
        <h2>{{ isAdmin ? "Add a user" : "Add a client" }}</h2>
        <p v-if="formError" class="alert" role="alert">{{ formError }}</p>
        <div class="form-grid form-grid-even">
          <div class="field">
            <label for="u-name">User name</label>
            <input id="u-name" v-model.trim="form.username" autocapitalize="none" spellcheck="false" required>
          </div>
          <div class="field">
            <label for="u-email">Email <span class="muted">(optional)</span></label>
            <input id="u-email" v-model.trim="form.email" type="email">
          </div>
          <div class="field" v-if="isAdmin">
            <label for="u-role">Role</label>
            <select id="u-role" v-model="form.role" @change="form.package_id = null">
              <option value="user">Client</option>
              <option value="reseller">Reseller</option>
              <option value="admin">Administrator</option>
            </select>
          </div>
          <div class="field" v-if="isAdmin && form.role === 'user' && resellers.length">
            <label for="u-parent">Client of</label>
            <select id="u-parent" v-model="form.parent_id" @change="form.package_id = null">
              <option :value="null">You (no reseller)</option>
              <option v-for="r in resellers" :key="r.id" :value="r.id">{{ r.username }}</option>
            </select>
          </div>
          <div class="field" v-if="form.role !== 'admin'">
            <label for="u-pkg">Package</label>
            <select id="u-pkg" v-model="form.package_id">
              <option :value="null">No limits</option>
              <option v-for="p in packagesFor(form.role, form.parent_id)" :key="p.id" :value="p.id">{{ p.name }}</option>
            </select>
          </div>
        </div>
        <p class="muted hint">Tela makes a password and shows it once.<template v-if="form.role === 'reseller'"> A reseller makes their own packages and client accounts; their package limits everything they and their clients have.</template></p>
        <div class="actions">
          <button class="button" type="submit" :disabled="busy || !form.username">{{ busy ? "Adding…" : "Add" }}</button>
          <button class="button button-quiet" type="button" @click="adding = false">Cancel</button>
        </div>
      </form>

      <section v-if="!users.length && !adding" class="panel empty">
        <h2>No clients yet</h2>
        <p>Add accounts for your clients. Each client sees and manages only their own websites, databases, email and DNS.</p>
        <button class="button" type="button" @click="openForm">Add a client</button>
      </section>
      <section v-else-if="users.length" class="panel table-panel">
        <table class="table db-table users-table">
          <thead><tr><th scope="col">Account</th><th scope="col">Package</th><th scope="col">Websites</th><th scope="col">Databases</th><th scope="col">Mailboxes</th><th scope="col"><span class="visually-hidden">Actions</span></th></tr></thead>
          <tbody>
            <template v-for="u in users" :key="u.id">
              <tr class="static-row">
                <td>
                  <span class="db-name">{{ u.username }}</span>
                  <span v-if="u.suspended" class="badge badge-warning">Suspended</span>
                  <small class="muted block">{{ ROLE_NAMES[u.role] }}<template v-if="u.parent"> of {{ u.parent.username }}</template><template v-if="u.email"> · {{ u.email }}</template></small>
                </td>
                <td data-label="Package">{{ u.role === "admin" ? "—" : (u.package ? u.package.name : "No limits") }}</td>
                <td data-label="Websites">{{ usageText(u.usage.websites, u.package && u.package.limits.websites) }}</td>
                <td data-label="Databases">{{ usageText(u.usage.databases, u.package && u.package.limits.databases) }}</td>
                <td data-label="Mailboxes">{{ usageText(u.usage.mailboxes, u.package && u.package.limits.mailboxes) }}</td>
                <td class="row-actions">
                  <button class="button button-quiet" type="button" @click="editing === u.id ? editing = null : openEdit(u)">{{ editing === u.id ? "Close" : "Manage" }}</button>
                </td>
              </tr>
              <tr v-if="editing === u.id" class="static-row user-edit-row">
                <td colspan="6">
                  <form class="user-edit" @submit.prevent="saveEdit(u)">
                    <div class="form-grid form-grid-even">
                      <div class="field">
                        <label :for="'e-email-' + u.id">Email</label>
                        <input :id="'e-email-' + u.id" v-model.trim="edit.email" type="email">
                      </div>
                      <div class="field" v-if="isAdmin && u.id !== session.user.id && !u.parent">
                        <label :for="'e-role-' + u.id">Role</label>
                        <select :id="'e-role-' + u.id" v-model="edit.role">
                          <option value="user">Client</option>
                          <option value="reseller">Reseller</option>
                          <option value="admin">Administrator</option>
                        </select>
                      </div>
                      <div class="field" v-if="edit.role !== 'admin'">
                        <label :for="'e-pkg-' + u.id">Package</label>
                        <select :id="'e-pkg-' + u.id" v-model="edit.package_id">
                          <option :value="null">No limits</option>
                          <option v-for="p in packagesFor(edit.role, u.parent && u.parent.id)" :key="p.id" :value="p.id">{{ p.name }}</option>
                        </select>
                      </div>
                    </div>
                    <p class="muted hint" v-if="u.last_login_at">Last signed in {{ formatDate(u.last_login_at) }}.</p>
                    <div class="actions">
                      <button class="button" type="submit" :disabled="busy">Save</button>
                      <template v-if="u.id !== session.user.id">
                        <button v-if="u.role !== 'admin' && !u.suspended" class="button button-quiet" type="button" :disabled="busy" @click="impersonate(u)">Sign in as {{ u.username }}</button>
                        <button class="button button-quiet" type="button" :disabled="busy" @click="resetPassword(u)">New password</button>
                        <button v-if="u.role !== 'admin'" class="button button-quiet" type="button" :disabled="busy" @click="suspend(u, !u.suspended)">{{ u.suspended ? "Unsuspend" : "Suspend" }}</button>
                        <template v-if="confirmDelete === u.id">
                          <button class="button button-danger button-small" type="button" :disabled="busy" @click="remove(u)">Delete {{ u.username }}</button>
                          <button class="button button-quiet" type="button" @click="confirmDelete = null">Cancel</button>
                        </template>
                        <button v-else class="button button-quiet danger-text" type="button" @click="confirmDelete = u.id">Delete</button>
                      </template>
                    </div>
                  </form>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </section>
    </template>

    <PackagesPanel v-if="users && tab === 'packages'" :packages="packages" :is-admin="isAdmin" @changed="load" />
  `,
};

// ---------------------------------------------------------------------------
// Your own account
// ---------------------------------------------------------------------------

export const AccountView = {
  setup() {
    const data = ref(null);
    const error = ref("");
    const form = reactive({ current: "", next: "", again: "" });
    const formError = ref("");
    const busy = ref(false);

    onMounted(async () => {
      try {
        data.value = await api("/api/account");
      } catch (err) {
        error.value = err.message;
      }
    });

    async function changePassword() {
      formError.value = "";
      if (form.next !== form.again) {
        formError.value = "The new passwords don't match.";
        return;
      }
      busy.value = true;
      try {
        await api("/api/account/password", { method: "POST", body: { current_password: form.current, new_password: form.next } });
        // Every session ends with a new password, this one too.
        session.user = null;
        session.csrf = "";
      } catch (err) {
        formError.value = err.message;
      } finally {
        busy.value = false;
      }
    }

    const kinds = computed(() => {
      if (!data.value?.usage) return [];
      return Object.keys(LIMIT_LABELS).filter((k) => k !== "users" || data.value.user.role === "reseller");
    });
    return { data, error, form, formError, busy, changePassword, kinds, session, usageText, LIMIT_LABELS, ROLE_NAMES };
  },
  template: `
    <header class="page-head"><h1>Account</h1></header>
    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <template v-if="data">
      <section class="panel account-panel">
        <h2>{{ data.user.username }}</h2>
        <p class="muted">{{ ROLE_NAMES[data.user.role] }}<template v-if="data.email"> · {{ data.email }}</template></p>
        <template v-if="data.user.role !== 'admin'">
          <dl class="facts">
            <div><dt>Package</dt><dd>{{ data.package ? data.package.name : "No limits" }}</dd></div>
            <div v-for="k in kinds" :key="k"><dt>{{ LIMIT_LABELS[k] }}</dt>
              <dd>{{ usageText(data.usage[k], data.package && data.package.limits[k]) }}</dd></div>
          </dl>
          <p v-if="data.user.role === 'reseller'" class="muted hint">Your package counts your own things and your clients' together.</p>
        </template>
      </section>

      <form v-if="!session.impersonator" class="panel form-panel account-panel" @submit.prevent="changePassword">
        <h2>Change password</h2>
        <p v-if="formError" class="alert" role="alert">{{ formError }}</p>
        <div class="field"><label for="pw-current">Current password</label>
          <input id="pw-current" v-model="form.current" type="password" autocomplete="current-password" required></div>
        <div class="field"><label for="pw-new">New password</label>
          <input id="pw-new" v-model="form.next" type="password" autocomplete="new-password" minlength="12" required></div>
        <div class="field"><label for="pw-again">New password again</label>
          <input id="pw-again" v-model="form.again" type="password" autocomplete="new-password" minlength="12" required></div>
        <p class="muted hint">At least 12 characters. You'll be signed out everywhere and sign in again with the new password.</p>
        <div class="actions"><button class="button" type="submit" :disabled="busy">{{ busy ? "Saving…" : "Change password" }}</button></div>
      </form>
    </template>
  `,
};

// ---------------------------------------------------------------------------
// Home page for clients and resellers: their package and their websites
// ---------------------------------------------------------------------------

export const OverviewView = {
  setup() {
    const account = ref(null);
    const sites = ref(null);
    const error = ref("");

    onMounted(async () => {
      try {
        const [a, w] = await Promise.all([api("/api/account"), api("/api/websites")]);
        account.value = a;
        sites.value = w.websites;
      } catch (err) {
        error.value = err.message;
      }
    });

    const meters = computed(() => {
      const a = account.value;
      if (!a) return [];
      const kinds = Object.keys(LIMIT_LABELS).filter((k) => k !== "users" || a.user.role === "reseller");
      return kinds.map((k) => {
        const limit = a.package ? a.package.limits[k] : null;
        const used = a.usage[k];
        return {
          label: LIMIT_LABELS[k],
          detail: usageText(used, limit),
          pct: limit === null ? null : limit === 0 ? 100 : Math.min((used / limit) * 100, 100),
        };
      });
    });

    return { account, sites, error, meters, navigate };
  },
  template: `
    <header class="page-head">
      <h1>Welcome{{ account ? ", " + account.user.username : "" }}</h1>
      <p v-if="account">{{ account.package ? "Package: " + account.package.name : "No limits on your account" }}</p>
    </header>
    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <p v-else-if="!account" class="loading">Loading…</p>
    <div v-if="account" class="dashboard">
      <section class="panel">
        <h2>Your package</h2>
        <ul class="meters">
          <li v-for="m in meters" :key="m.label">
            <div class="meter-label"><span>{{ m.label }}</span><span>{{ m.detail }}</span></div>
            <div v-if="m.pct !== null" class="meter" :data-level="m.pct >= 85 ? 'high' : 'normal'"
                 role="meter" :aria-label="m.label" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="Math.round(m.pct)">
              <div class="meter-fill" :style="{ width: m.pct.toFixed(1) + '%' }"></div>
            </div>
          </li>
        </ul>
      </section>
      <section class="panel">
        <h2>Websites</h2>
        <p v-if="sites && !sites.length" class="muted">No websites yet.</p>
        <ul v-else-if="sites" class="services">
          <li v-for="s in sites" :key="s.domain">
            <div><a :href="'/websites/' + s.domain" @click.prevent="navigate('/websites/' + s.domain)">{{ s.domain }}</a>
              <small>PHP {{ s.php_version }}</small></div>
            <span class="state" :data-state="s.suspended ? 'failed' : 'active'">{{ s.suspended ? "Suspended" : "Online" }}</span>
          </li>
        </ul>
        <div class="actions"><button class="button button-secondary" type="button" @click="navigate('/websites')">All websites</button></div>
      </section>
    </div>
  `,
};
