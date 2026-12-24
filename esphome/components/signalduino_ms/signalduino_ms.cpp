#include "signalduino_ms.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <cstdio>

namespace esphome::signalduino_ms {

static constexpr size_t MAX_PATTERNS = 8;
static constexpr size_t MAX_PULSES = 254;
static constexpr size_t MIN_PULSES = 40;
static constexpr int32_t MIN_SIGNAL_PULSE_US = 90;
static constexpr int32_t SYNC_MIN_FACTOR = 6;
static constexpr int32_t SYNC_MAX_FACTOR = 45;
static constexpr int32_t SYNC_MAX_US = 17000;

struct PulsePattern {
  int32_t duration;
  uint16_t count;
};

struct GroupedCapture {
  std::array<PulsePattern, MAX_PATTERNS> patterns{};
  std::array<uint8_t, MAX_PULSES> sequence{};
  size_t pattern_count{0};
  size_t sequence_count{0};
};

bool SignalDuinoMSComponent::on_receive(remote_base::RemoteReceiveData data) {
  std::string message;
  if (this->format_message_(data.get_raw_data(), message)) {
    for (auto *trigger : this->triggers_)
      trigger->trigger(message);
  }
  return false;
}

static bool group_pulse_patterns(std::span<const int32_t> timings,
                                 GroupedCapture &capture) {
  const size_t pulse_count = std::min(timings.size(), MAX_PULSES);
  for (size_t pulse_index = 0; pulse_index < pulse_count; pulse_index++) {
    const int32_t pulse = timings[pulse_index];
    if (pulse == 0 || std::abs(pulse) < MIN_SIGNAL_PULSE_US)
      continue;

    size_t matched = capture.pattern_count;
    for (size_t pattern_index = 0; pattern_index < capture.pattern_count; pattern_index++) {
      const int32_t pattern = capture.patterns[pattern_index].duration;
      if ((pulse > 0) != (pattern > 0))
        continue;
      const int64_t delta = std::llabs(static_cast<int64_t>(pulse) - pattern);
      if (delta * 5 <= std::llabs(static_cast<int64_t>(pulse))) {
        matched = pattern_index;
        break;
      }
    }

    if (matched == capture.pattern_count) {
      if (capture.pattern_count == MAX_PATTERNS)
        return false;
      capture.patterns[capture.pattern_count] = {pulse, 0};
      capture.pattern_count++;
    }

    PulsePattern &pattern = capture.patterns[matched];
    pattern.count++;
    pattern.duration = (pattern.duration + pulse) / 2;
    capture.sequence[capture.sequence_count++] = static_cast<uint8_t>(matched);
  }

  return capture.sequence_count >= MIN_PULSES && capture.pattern_count >= 2;
}

static int8_t detect_clock_pattern(const GroupedCapture &capture) {
  const float clock_threshold = capture.sequence_count * 0.17f;
  int8_t clock_index = -1;
  for (size_t pattern_index = 0; pattern_index < capture.pattern_count; pattern_index++) {
    if (capture.patterns[pattern_index].duration > 0 &&
        capture.patterns[pattern_index].count > clock_threshold &&
        (clock_index < 0 ||
         capture.patterns[pattern_index].duration < capture.patterns[clock_index].duration)) {
      clock_index = static_cast<int8_t>(pattern_index);
    }
  }
  return clock_index;
}

static int8_t detect_sync_pattern(const GroupedCapture &capture, int8_t clock_index) {
  const int32_t clock = capture.patterns[clock_index].duration;
  for (int8_t pattern_index = static_cast<int8_t>(capture.pattern_count) - 1;
       pattern_index >= 0; pattern_index--) {
    const int32_t pulse = capture.patterns[pattern_index].duration;
    const int32_t sync_duration = std::abs(pulse);
    if (pulse >= 0 || sync_duration >= SYNC_MAX_US || sync_duration / clock > SYNC_MAX_FACTOR ||
        sync_duration <= SYNC_MIN_FACTOR * clock ||
        capture.patterns[pattern_index].count <= 1 ||
        capture.patterns[pattern_index].count >= capture.sequence_count * 0.08f)
      continue;

    const size_t sync_search_length =
        std::min<size_t>(120, capture.sequence_count - MIN_PULSES);
    for (size_t sequence_index = 0;
         sequence_index < sync_search_length && sequence_index + 1 < capture.sequence_count;
         sequence_index++) {
      if (capture.sequence[sequence_index] == static_cast<uint8_t>(clock_index) &&
          capture.sequence[sequence_index + 1] == static_cast<uint8_t>(pattern_index))
        return pattern_index;
    }
  }
  return -1;
}

static bool serialize_ms_message(const GroupedCapture &capture, int8_t clock_index,
                                 int8_t sync_index, bool overflow, std::string &message) {
  char field[32];
  message = "MS;";
  for (size_t pattern_index = 0; pattern_index < capture.pattern_count; pattern_index++) {
    const int length = std::snprintf(
        field, sizeof(field), "P%u=%ld;", static_cast<unsigned>(pattern_index),
        static_cast<long>(capture.patterns[pattern_index].duration));
    if (length <= 0 || static_cast<size_t>(length) >= sizeof(field))
      return false;
    message.append(field, static_cast<size_t>(length));
  }

  message += "D=";
  for (size_t pulse_index = 0; pulse_index < capture.sequence_count; pulse_index++) {
    const uint8_t value = capture.sequence[pulse_index];
    message.push_back(value < 10 ? static_cast<char>('0' + value)
                                : static_cast<char>('A' + value - 10));
  }

  const int suffix_length =
      std::snprintf(field, sizeof(field), ";CP=%x;SP=%d;%s",
                    static_cast<unsigned>(clock_index), static_cast<int>(sync_index),
                    overflow ? "O;" : "");
  if (suffix_length <= 0 || static_cast<size_t>(suffix_length) >= sizeof(field))
    return false;
  message.append(field, static_cast<size_t>(suffix_length));
  return true;
}

bool SignalDuinoMSComponent::format_message_(std::span<const int32_t> timings,
                                              std::string &message) const {
  if (timings.size() < MIN_PULSES)
    return false;

  const bool overflow = timings.size() > MAX_PULSES;
  GroupedCapture capture;
  if (!group_pulse_patterns(timings, capture))
    return false;

  const int8_t clock_index = detect_clock_pattern(capture);
  if (clock_index < 0)
    return false;

  const int8_t sync_index = detect_sync_pattern(capture, clock_index);
  // A stable clock is sufficient to forward an otherwise grouped burst. Generic
  // decoders can still learn it; known protocols require a concrete sync index.
  return serialize_ms_message(capture, clock_index, sync_index, overflow, message);
}

}  // namespace esphome::signalduino_ms