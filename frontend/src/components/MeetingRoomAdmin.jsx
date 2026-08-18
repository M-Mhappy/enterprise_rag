import { DoorOpen, Plus, RefreshCw, Unlock } from "lucide-react";
import { useEffect, useState } from "react";
import {
  adminCreateRoom,
  adminListRooms,
  adminUnlockBooking,
  adminUpdateRoom,
  listRoomBookings,
} from "../lib/api.js";

function todayStr() {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

const EMPTY_FORM = { name: "", capacity: "", location: "", equipment: "" };

export default function MeetingRoomAdmin({ token }) {
  const [date] = useState(todayStr());
  const [form, setForm] = useState(EMPTY_FORM);
  const [rooms, setRooms] = useState([]);
  const [bookingsByRoom, setBookingsByRoom] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const list = await adminListRooms(token);
      setRooms(list);
      const entries = await Promise.all(
        list.map(async (room) => [room.id, await listRoomBookings(token, room.id, date)]),
      );
      setBookingsByRoom(Object.fromEntries(entries));
    } catch (exc) {
      setError(exc.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  function setField(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function handleCreate(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      await adminCreateRoom(token, {
        name: form.name,
        capacity: Number(form.capacity),
        location: form.location,
        equipment: form.equipment,
      });
      setNotice(`会议室「${form.name}」已创建`);
      setForm(EMPTY_FORM);
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function handleToggleActive(room) {
    setError("");
    setNotice("");
    try {
      await adminUpdateRoom(token, room.id, { is_active: !room.is_active });
      setNotice(`会议室「${room.name}」已${room.is_active ? "停用" : "启用"}`);
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function handleUnlock(bookingId, roomName) {
    setError("");
    setNotice("");
    try {
      await adminUnlockBooking(token, bookingId);
      setNotice(`已解锁「${roomName}」的该时段`);
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  return (
    <div className="dashboard-grid admin-scroll-region">
      <section className="panel span-2">
        <h3>
          <Plus size={16} /> 新增会议室
        </h3>
        <form className="ops-form" onSubmit={handleCreate}>
          <div className="ops-form-row">
            <label>
              会议室号
              <input
                type="text"
                required
                maxLength={64}
                value={form.name}
                onChange={(e) => setField("name", e.target.value)}
              />
            </label>
            <label>
              容量（人数）
              <input
                type="number"
                required
                min="1"
                value={form.capacity}
                onChange={(e) => setField("capacity", e.target.value)}
              />
            </label>
            <label>
              位置
              <input
                type="text"
                value={form.location}
                onChange={(e) => setField("location", e.target.value)}
              />
            </label>
            <label>
              设备
              <input
                type="text"
                value={form.equipment}
                onChange={(e) => setField("equipment", e.target.value)}
              />
            </label>
          </div>
          <div className="ops-form-actions">
            <button type="submit" className="primary-button">
              创建
            </button>
            <button type="button" className="ghost" onClick={refresh} disabled={loading}>
              <RefreshCw size={16} /> 刷新
            </button>
          </div>
        </form>

        {error && <div className="inline-error">{error}</div>}
        {notice && <div className="inline-success">{notice}</div>}
      </section>

      <section className="panel span-2">
        <h3>
          <DoorOpen size={16} /> 会议室管理（{date} 预约情况）
        </h3>
        {rooms.length === 0 && !loading && <div className="empty-state">暂无会议室</div>}
        {rooms.map((room) => {
          const bookings = bookingsByRoom[room.id] || [];
          return (
            <div key={room.id} className="ops-item">
              <div className="ops-item-head">
                <strong>
                  {room.name}
                  {!room.is_active && <span className="status-badge status-withdrawn">已停用</span>}
                </strong>
                <button className="ghost small" onClick={() => handleToggleActive(room)}>
                  {room.is_active ? "停用" : "启用"}
                </button>
              </div>
              <div className="ops-item-body">
                <span className="muted">
                  容量 {room.capacity} · {room.location || "未标注位置"}
                  {room.equipment ? ` · ${room.equipment}` : ""}
                </span>
                {bookings.length === 0 ? (
                  <span className="muted">今日暂无预约</span>
                ) : (
                  <div className="admin-booking-list">
                    {bookings.map((b) => (
                      <span key={b.id} className="admin-booking-chip">
                        {b.start_hour}:00-{b.start_hour + 1}:00 · {b.booker_name}
                        <button
                          className="danger ghost small"
                          onClick={() => handleUnlock(b.id, room.name)}
                        >
                          <Unlock size={12} /> 解锁
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </section>
    </div>
  );
}
