# Decisions

## Other Problems Found (Task 1 Audit)
- **Concurrent booking race condition (`High`)**: `create_booking` checks overlapping rows and commits without locking, allowing two simultaneous overlapping requests to both succeed.
- **Timezone / naive `DateTime` handling (`High`)**: `Booking.start` and `Booking.end` use naive `DateTime` columns and day range queries combine `time.min` without explicit `Asia/Kolkata` normalization, risking boundary shifts across `+05:30` / UTC inputs.
- **Missing input and rule validation (`Medium`)**: `POST /bookings` does not reject `end <= start`, durations outside `15–240` minutes or non-15-minute multiples, or office/role/lunch/buffer rules if enforced on direct creation.
- **Full room history scan (`Medium`)**: `create_booking` queries all bookings for `room_id` rather than filtering to the target date/window.
- **Missing `end` index and cascade rules (`Low`)**: `Booking.end` lacks an index for overlap scans, and foreign keys lack explicit `ondelete` policies where appropriate.