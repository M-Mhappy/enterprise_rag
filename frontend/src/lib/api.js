const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function apiRequest(path, { token, method = "GET", body, headers = {} } = {}) {
  const requestHeaders = { ...headers };
  let requestBody = body;

  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }
  if (body && !(body instanceof FormData)) {
    requestHeaders["Content-Type"] = "application/json";
    requestBody = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: requestHeaders,
    body: requestBody,
  });

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const detail = typeof payload === "object" && payload !== null ? payload.detail : payload;
    throw new ApiError(detail || `HTTP ${response.status}`, response.status);
  }
  return payload;
}

export function login(email, password) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: { email, password },
  });
}

export function me(token) {
  return apiRequest("/auth/me", { token });
}

// ---------- 会议室 ----------

export function listAvailableRooms(token, bookingDate, minCapacity = 1) {
  return apiRequest(
    `/meeting-rooms/available?booking_date=${bookingDate}&min_capacity=${minCapacity}`,
    { token },
  );
}

export function listRoomBookings(token, roomId, bookingDate) {
  return apiRequest(`/meeting-rooms/${roomId}/bookings?booking_date=${bookingDate}`, { token });
}

export function bookRoom(token, body) {
  return apiRequest("/meeting-rooms/bookings", { token, method: "POST", body });
}

export function cancelBooking(token, bookingId) {
  return apiRequest(`/meeting-rooms/bookings/${bookingId}`, { token, method: "DELETE" });
}

// ---------- 请假 ----------

export function listMyLeaves(token) {
  return apiRequest("/leave-requests", { token });
}

export function submitLeave(token, body) {
  return apiRequest("/leave-requests", { token, method: "POST", body });
}

export function withdrawLeave(token, leaveId) {
  return apiRequest(`/leave-requests/${leaveId}/withdraw`, { token, method: "POST" });
}

// ---------- 报销 ----------

export function listMyExpenses(token) {
  return apiRequest("/expense-reports", { token });
}

export function submitExpense(token, formData) {
  // formData 为 multipart（字段 + 附件），apiRequest 不会强加 JSON 头
  return apiRequest("/expense-reports", { token, method: "POST", body: formData });
}

export function withdrawExpense(token, expenseId) {
  return apiRequest(`/expense-reports/${expenseId}/withdraw`, { token, method: "POST" });
}

// ---------- 通知 ----------

export function listNotifications(token) {
  return apiRequest("/notifications", { token });
}

export function markAllRead(token) {
  return apiRequest("/notifications/read-all", { token, method: "POST" });
}

// ---------- 管理员 ----------

export function adminListPendingLeaves(token) {
  return apiRequest("/admin/leave-requests/pending", { token });
}

export function adminReviewLeave(token, leaveId, body) {
  return apiRequest(`/admin/leave-requests/${leaveId}/review`, { token, method: "POST", body });
}

export function adminListPendingExpenses(token) {
  return apiRequest("/admin/expense-reports/pending", { token });
}

export function adminReviewExpense(token, expenseId, body) {
  return apiRequest(`/admin/expense-reports/${expenseId}/review`, { token, method: "POST", body });
}

export function adminCreateRoom(token, body) {
  return apiRequest("/admin/meeting-rooms", { token, method: "POST", body });
}

export function adminListRooms(token) {
  return apiRequest("/admin/meeting-rooms", { token });
}

export function adminUpdateRoom(token, roomId, body) {
  return apiRequest(`/admin/meeting-rooms/${roomId}`, { token, method: "PUT", body });
}

export function adminUnlockBooking(token, bookingId) {
  return apiRequest(`/admin/meeting-rooms/bookings/${bookingId}/unlock`, { token, method: "POST" });
}
