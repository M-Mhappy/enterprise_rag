import { DoorOpen, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  bookRoom,
  cancelBooking,
  listAvailableRooms,
  listRoomBookings,
} from "../lib/api.js";

const HOURS = [9, 10, 11, 12, 13, 14, 15, 16]; // 9:00-10:00 … 16:00-17:00

function todayStr() {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

export default function MeetingRooms({ token }) {
  const [date] = useState(todayStr()); // 边界：仅当天可约
  const [minCapacity, setMinCapacity] = useState(1);
  const [rooms, setRooms] = useState([]);
  const [bookingsByRoom, setBookingsByRoom] = useState({});
  const [myUserId, setMyUserId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const data = await listAvailableRooms(token, date, minCapacity);
      setRooms(data);
      // 并行拉取每个房间的预约情况（展示预约人）
      const entries = await Promise.all(
        data.map(async (room) => [room.id, await listRoomBookings(token, room.id, date)]),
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
    // 从 /auth/me 拿当前用户 id，用于判断"我的预约"
    (async () => {
      try {
        const resp = await fetch(
          `${import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"}/auth/me`,
          { headers: { Authorization: `Bearer ${token}` } },
        );
        if (resp.ok) {
          const me = await resp.json();
          setMyUserId(me.id);
        }
      } catch {
        // 忽略，仅在无法判断时取消按钮不显示
      }
    })();
  }, []);

  const busyMap = useMemo(() => {
    // roomId -> { startHour: { bookingId, bookerName, userId } }
    const map = {};
    for (const [roomId, bookings] of Object.entries(bookingsByRoom)) {
      map[roomId] = {};
      for (const b of bookings) {
        if (b.status === "active") {
          map[roomId][b.start_hour] = b;
        }
      }
    }
    return map;
  }, [bookingsByRoom]);

  async function handleBookSlot(roomId, hour) {
    setError("");
    setNotice("");
    try {
      await bookRoom(token, { room_id: roomId, booking_date: date, start_hour: hour });
      setNotice("预约成功，时段已锁定");
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function handleCancel(bookingId) {
    setError("");
    setNotice("");
    try {
      await cancelBooking(token, bookingId);
      setNotice("已取消预约，时段已释放");
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  return (
    <div className="panel meeting-panel">
      <div className="panel-heading">
        <h2>
          <DoorOpen size={18} /> 会议室预约
        </h2>
        <span className="muted">{date}（仅当天可约，9:00-17:00，1 小时为单位）</span>
      </div>

      <div className="meeting-toolbar">
        <label className="muted">
          最少容纳人数
          <input
            type="number"
            min="1"
            value={minCapacity}
            onChange={(e) => setMinCapacity(Number(e.target.value))}
            className="meeting-capacity-input"
          />
        </label>
        <button className="primary-button" onClick={refresh} disabled={loading}>
          <RefreshCw size={16} /> {loading ? "刷新中..." : "刷新"}
        </button>
      </div>

      {error && <div className="inline-error">{error}</div>}
      {notice && <div className="inline-success">{notice}</div>}

      {rooms.length === 0 && !loading && (
        <div className="empty-state">没有符合条件的可用会议室</div>
      )}

      <div className="meeting-room-grid">
        {rooms.map((room) => {
          const busy = busyMap[room.id] || {};
          return (
            <div key={room.id} className="meeting-room-card">
              <div className="meeting-room-header">
                <strong>{room.name}</strong>
                <span className="muted">
                  容量 {room.capacity} · {room.location || "未标注位置"}
                  {room.equipment ? ` · ${room.equipment}` : ""}
                </span>
              </div>
              <div className="meeting-hour-grid">
                {HOURS.map((hour) => {
                  const booking = busy[hour];
                  if (booking) {
                    return (
                      <div key={hour} className="meeting-hour taken">
                        <span className="meeting-hour-label">{hour}:00 已约</span>
                        <span className="meeting-booker">{booking.booker_name}</span>
                        {myUserId === booking.user_id && (
                          <button
                            className="danger ghost small"
                            onClick={() => handleCancel(booking.id)}
                          >
                            取消
                          </button>
                        )}
                      </div>
                    );
                  }
                  return (
                    <button
                      key={hour}
                      className="meeting-hour free"
                      onClick={() => handleBookSlot(room.id, hour)}
                    >
                      {hour}:00 预约
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
