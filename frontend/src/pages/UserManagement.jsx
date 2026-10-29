
import { useEffect, useMemo, useState } from "react";
import { api } from "../services/api";
import {
  Users,
  UserCheck,
  UserX,
  ShieldCheck,
  Search,
  RefreshCw,
  CheckCircle,
  AlertCircle,
  Filter,
} from "lucide-react";

const ROLES = ["Admin", "Campaign Manager", "Communication Team"];

function UserManagement() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [updatingUser, setUpdatingUser] = useState(null);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");

  const fetchUsers = async (showLoader = false) => {
    if (showLoader) {
      setRefreshing(true);
    }

    setError("");

    try {
      const response = await api.get("/api/admin/users");
      setUsers(Array.isArray(response.data) ? response.data : []);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load users. Please try again."
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    const timer = window.setTimeout(() => {
      fetchUsers();
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);

  const filteredUsers = useMemo(() => {
    const term = search.trim().toLowerCase();

    return users.filter((user) => {
      const matchesSearch =
        user.name?.toLowerCase().includes(term) ||
        user.email?.toLowerCase().includes(term);

      const matchesRole =
        roleFilter === "All" || user.role === roleFilter;

      const matchesStatus =
        statusFilter === "All" ||
        (statusFilter === "Active" && user.is_active) ||
        (statusFilter === "Inactive" && !user.is_active);

      return matchesSearch && matchesRole && matchesStatus;
    });
  }, [users, search, roleFilter, statusFilter]);

  const totalUsers = users.length;
  const activeUsers = users.filter((user) => user.is_active).length;
  const inactiveUsers = totalUsers - activeUsers;
  const adminUsers = users.filter(
    (user) => user.role?.toLowerCase() === "admin"
  ).length;

  const changeRole = async (userId, role) => {
    setError("");
    setMessage("");
    setUpdatingUser(userId);

    try {
      await api.patch(`/api/admin/users/${userId}/role`, { role });

      setUsers((previous) =>
        previous.map((user) =>
          user.user_id === userId ? { ...user, role } : user
        )
      );

      setMessage("User role updated successfully.");
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to update the user's role."
      );
      await fetchUsers();
    } finally {
      setUpdatingUser(null);
    }
  };

  const toggleStatus = async (user) => {
    setError("");
    setMessage("");

    const nextStatus = !user.is_active;
    const confirmed = window.confirm(
      `Are you sure you want to ${
        nextStatus ? "activate" : "deactivate"
      } ${user.name}'s account?`
    );

    if (!confirmed) return;

    setUpdatingUser(user.user_id);

    try {
      await api.patch(
        `/api/admin/users/${user.user_id}/status`,
        null,
        { params: { is_active: nextStatus } }
      );

      setUsers((previous) =>
        previous.map((item) =>
          item.user_id === user.user_id
            ? { ...item, is_active: nextStatus }
            : item
        )
      );

      setMessage(
        `${user.name}'s account was ${
          nextStatus ? "activated" : "deactivated"
        } successfully.`
      );
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to update the user's account status."
      );
      await fetchUsers();
    } finally {
      setUpdatingUser(null);
    }
  };

  return (
    <main className="user-management">
      <div className="user-management-heading">
        <div>
          <span className="user-management-eyebrow">
            ADMINISTRATION
          </span>
          <h1>User Management</h1>
          <p>
            Manage user accounts, permissions, and access to JanConnect.
          </p>
        </div>

        <button
          type="button"
          className="um-refresh-button"
          onClick={() => fetchUsers(true)}
          disabled={refreshing || loading}
        >
          <RefreshCw size={16} className={refreshing ? "um-spinning" : ""} />
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {message && (
        <div className="um-notice um-notice-success" role="status">
          <CheckCircle size={19} />
          <span>{message}</span>
          <button
            type="button"
            aria-label="Dismiss success message"
            onClick={() => setMessage("")}
          >
            ×
          </button>
        </div>
      )}

      {error && (
        <div className="um-notice um-notice-error" role="alert">
          <AlertCircle size={19} />
          <span>{String(error)}</span>
          <button
            type="button"
            aria-label="Dismiss error message"
            onClick={() => setError("")}
          >
            ×
          </button>
        </div>
      )}

      <section className="um-stats" aria-label="User statistics">
        <article className="um-stat-card">
          <div className="um-stat-icon um-icon-purple">
            <Users size={21} />
          </div>
          <div>
            <p>Total users</p>
            <h2>{totalUsers}</h2>
          </div>
        </article>

        <article className="um-stat-card">
          <div className="um-stat-icon um-icon-green">
            <UserCheck size={21} />
          </div>
          <div>
            <p>Active users</p>
            <h2>{activeUsers}</h2>
          </div>
        </article>

        <article className="um-stat-card">
          <div className="um-stat-icon um-icon-orange">
            <UserX size={21} />
          </div>
          <div>
            <p>Inactive users</p>
            <h2>{inactiveUsers}</h2>
          </div>
        </article>

        <article className="um-stat-card">
          <div className="um-stat-icon um-icon-yellow">
            <ShieldCheck size={21} />
          </div>
          <div>
            <p>Administrators</p>
            <h2>{adminUsers}</h2>
          </div>
        </article>
      </section>

      <section className="um-users-panel">
        <div className="um-panel-heading">
          <div>
            <h2>Registered users</h2>
            <p>Search accounts and manage their access.</p>
          </div>
          <span className="um-count">
            {filteredUsers.length} of {totalUsers} users
          </span>
        </div>

        <div className="um-filters">
          <div className="um-search">
            <Search size={18} />
            <input
              type="search"
              placeholder="Search name or email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search users by name or email"
            />
          </div>

          <label className="um-filter">
            <Filter size={16} />
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              aria-label="Filter users by role"
            >
              <option value="All">All roles</option>
              {ROLES.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
          </label>

          <label className="um-filter">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter users by status"
            >
              <option value="All">All statuses</option>
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
            </select>
          </label>

          <button
            type="button"
            className="um-clear-button"
            onClick={() => {
              setSearch("");
              setRoleFilter("All");
              setStatusFilter("All");
            }}
          >
            Clear filters
          </button>
        </div>

        {loading ? (
          <div className="um-empty-state">Loading users...</div>
        ) : error && users.length === 0 ? (
          <div className="um-empty-state">
            Unable to load users. Use Refresh to try again.
          </div>
        ) : (
          <div className="um-table-wrapper">
            <table className="um-table">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Role</th>
                  <th>Account status</th>
                  <th>Joined</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filteredUsers.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="um-no-results">
                      No users match your search or filters.
                    </td>
                  </tr>
                ) : (
                  filteredUsers.map((user) => (
                    <tr key={user.user_id}>
                      <td>
                        <div className="um-user-cell">
                          <span className="um-avatar">
                            {user.name?.trim().charAt(0).toUpperCase() || "U"}
                          </span>
                          <div className="um-user-details">
                            <strong>{user.name}</strong>
                            <span>{user.email}</span>
                          </div>
                        </div>
                      </td>

                      <td>
                        <select
                          className="um-role-select"
                          value={user.role}
                          disabled={
                            updatingUser === user.user_id ||
                            !ROLES.includes(user.role)
                          }
                          onChange={(e) =>
                            changeRole(user.user_id, e.target.value)
                          }
                          aria-label={`Role for ${user.name}`}
                        >
                          {ROLES.map((role) => (
                            <option key={role} value={role}>
                              {role}
                            </option>
                          ))}
                        </select>
                      </td>

                      <td>
                        <span
                          className={`um-status ${
                            user.is_active ? "um-status-active" : "um-status-inactive"
                          }`}
                        >
                          <span />
                          {user.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>

                      <td>
                        {user.created_at
                          ? new Date(user.created_at).toLocaleDateString()
                          : "—"}
                      </td>

                      <td>
                        <button
                          type="button"
                          className={`um-action-button ${
                            user.is_active ? "um-deactivate" : "um-activate"
                          }`}
                          disabled={updatingUser === user.user_id}
                          onClick={() => toggleStatus(user)}
                        >
                          {updatingUser === user.user_id
                            ? "Updating..."
                            : user.is_active
                              ? "Deactivate"
                              : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}

export default UserManagement;
