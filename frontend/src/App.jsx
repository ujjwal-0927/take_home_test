import { useState } from "react";
import DateNav from "./components/DateNav.jsx";
import RoomList from "./components/RoomList.jsx";
import BookingList from "./components/BookingList.jsx";
import SlotFinder from "./components/SlotFinder.jsx";

const FIRST_SEEDED_DAY = "2026-12-07";

export default function App() {
  const [date, setDate] = useState(FIRST_SEEDED_DAY);
  const [bookingRefreshKey, setBookingRefreshKey] = useState(0);

  return (
    <main>
      <header>
        <h1>RoomBook</h1>
        <DateNav date={date} onChange={setDate} />
      </header>
      <div className="layout">
        <RoomList />
        <SlotFinder
          date={date}
          onBookingCreated={() => setBookingRefreshKey((k) => k + 1)}
        />
        <BookingList key={`${date}-${bookingRefreshKey}`} date={date} />
      </div>
    </main>
  );
}