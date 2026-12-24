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

bool SignalDuinoMSComponent::on_receive(remote_base::RemoteReceiveData data) {
  std::string message;
  if (this->format_message_(data.get_raw_data(), message)) {
    for (auto *trigger : this->triggers_)
      trigger->trigger(message);
  }
  return false;
}

bool SignalDuinoMSComponent::format_message_(std::span<const int32_t> timings,
                                             std::string &message) const {
  if (timings.size() < MIN_PULSES)
    return false;

  const bool overflow = timings.size() > MAX_PULSES;
  const size_t pulse_count = std::min(timings.size(), MAX_PULSES);
  std::array<PulsePattern, MAX_PATTERNS> patterns{};
  std::array<uint8_t, MAX_PULSES> sequence{};
  size_t pattern_count = 0;
  size_t sequence_count = 0;

  for (size_t pulse_index = 0; pulse_index < pulse_count; pulse_index++) {
    const int32_t pulse = timings[pulse_index];
    if (pulse == 0 || std::abs(pulse) < MIN_SIGNAL_PULSE_US)
      continue;

    size_t matched = pattern_count;
    for (size_t pattern_index = 0; pattern_index < pattern_count; pattern_index++) {
      const int32_t pattern = patterns[pattern_index].duration;
      if ((pulse > 0) != (pattern > 0))
        continue;
      const int64_t delta = std::llabs(static_cast<int64_t>(pulse) - pattern);
      if (delta * 5 <= std::llabs(static_cast<int64_t>(pulse))) {
        matched = pattern_index;
        break;
      }
    }

    if (matched == pattern_count) {
      if (pattern_count == MAX_PATTERNS)
        return false;
      patterns[pattern_count] = {pulse, 0};
      pattern_count++;
    }

    PulsePattern &pattern = patterns[matched];
    pattern.count++;
    pattern.duration = (pattern.duration + pulse) / 2;
    sequence[sequence_count++] = static_cast<uint8_t>(matched);
  }

  if (sequence_count < MIN_PULSES || pattern_count < 2)
    return false;

  const float clock_threshold = sequence_count * 0.17f;
  int8_t clock_index = -1;
  for (size_t pattern_index = 0; pattern_index < pattern_count; pattern_index++) {
    if (patterns[pattern_index].duration > 0 && patterns[pattern_index].count > clock_threshold &&
        (clock_index < 0 || patterns[pattern_index].duration < patterns[clock_index].duration)) {
      clock_index = static_cast<int8_t>(pattern_index);
    }
  }
  if (clock_index < 0)
    return false;

  const int32_t clock = patterns[clock_index].duration;
  int8_t sync_index = -1;
  for (int8_t pattern_index = static_cast<int8_t>(pattern_count) - 1; pattern_index >= 0; pattern_index--) {
    const int32_t pulse = patterns[pattern_index].duration;
    const int32_t sync_duration = std::abs(pulse);
    if (pulse >= 0 || sync_duration >= SYNC_MAX_US || sync_duration / clock > SYNC_MAX_FACTOR ||
        sync_duration <= SYNC_MIN_FACTOR * clock || patterns[pattern_index].count <= 1 ||
        patterns[pattern_index].count >= sequence_count * 0.08f)
      continue;

    const size_t sync_search_length = std::min<size_t>(120, sequence_count - MIN_PULSES);
    bool sync_pair_found = false;
        for (size_t sequence_index = 0;
          sequence_index < sync_search_length && sequence_index + 1 < sequence_count;
          sequence_index++) {
      if (sequence[sequence_index] == clock_index && sequence[sequence_index + 1] == pattern_index) {
        sync_pair_found = true;
        break;
      }
    }
    if (sync_pair_found) {
      sync_index = static_cast<int8_t>(pattern_index);
      break;
    }
  }
  // A stable clock is sufficient to forward an otherwise grouped burst. Generic
  // decoders can still learn it; known protocols require a concrete sync index.
  char field[32];
  message = "MS;";
  for (size_t pattern_index = 0; pattern_index < pattern_count; pattern_index++) {
    const int length = std::snprintf(field, sizeof(field), "P%u=%ld;", static_cast<unsigned>(pattern_index),
                                     static_cast<long>(patterns[pattern_index].duration));
    if (length <= 0 || static_cast<size_t>(length) >= sizeof(field))
      return false;
    message.append(field, static_cast<size_t>(length));
  }

  message += "D=";
  for (size_t pulse_index = 0; pulse_index < sequence_count; pulse_index++) {
    const uint8_t value = sequence[pulse_index];
    message.push_back(value < 10 ? static_cast<char>('0' + value) : static_cast<char>('A' + value - 10));
  }

  const int suffix_length = std::snprintf(field, sizeof(field), ";CP=%x;SP=%d;%s",
                                          static_cast<unsigned>(clock_index),
                                          static_cast<int>(sync_index), overflow ? "O;" : "");
  if (suffix_length <= 0 || static_cast<size_t>(suffix_length) >= sizeof(field))
    return false;
  message.append(field, static_cast<size_t>(suffix_length));
  return true;
}

}  // namespace esphome::signalduino_ms