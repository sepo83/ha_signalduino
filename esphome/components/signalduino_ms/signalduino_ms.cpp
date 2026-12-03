#include "signalduino_ms.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <cstdio>

namespace esphome::signalduino_ms {

static constexpr size_t MAX_PATTERNS = 16;
static constexpr size_t MAX_PULSES = 254;
static constexpr size_t MIN_PULSES = 8;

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

bool SignalDuinoMSComponent::format_message_(const remote_base::RawTimings &timings, std::string &message) const {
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
    if (pulse == 0)
      continue;

    size_t matched = pattern_count;
    for (size_t pattern_index = 0; pattern_index < pattern_count; pattern_index++) {
      const int32_t pattern = patterns[pattern_index].duration;
      if ((pulse > 0) != (pattern > 0))
        continue;
      const int64_t delta = std::llabs(static_cast<int64_t>(pulse) - pattern);
      if (delta * 5 <= std::llabs(static_cast<int64_t>(pattern))) {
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
    const int64_t weighted = static_cast<int64_t>(pattern.duration) * pattern.count + pulse;
    pattern.count++;
    pattern.duration = static_cast<int32_t>(weighted / pattern.count);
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
  if (clock_index < 0) {
    for (size_t pattern_index = 0; pattern_index < pattern_count; pattern_index++) {
      if (patterns[pattern_index].duration > 0 &&
          (clock_index < 0 || patterns[pattern_index].duration < patterns[clock_index].duration)) {
        clock_index = static_cast<int8_t>(pattern_index);
      }
    }
  }
  if (clock_index < 0)
    return false;

  const int32_t clock = patterns[clock_index].duration;
  int8_t sync_index = -1;
  for (size_t pattern_index = 0; pattern_index < pattern_count; pattern_index++) {
    const int32_t pulse = patterns[pattern_index].duration;
    if (pulse >= 0 || std::abs(pulse) > 17000)
      continue;
    const float sync_factor = static_cast<float>(-pulse) / clock;
    if (sync_factor >= 6.0f && sync_factor <= 45.0f &&
        (sync_index < 0 || pulse < patterns[sync_index].duration)) {
      sync_index = static_cast<int8_t>(pattern_index);
    }
  }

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

  const int suffix_length = sync_index >= 0
      ? std::snprintf(field, sizeof(field), ";CP=%x;SP=%x;%s", static_cast<unsigned>(clock_index),
                      static_cast<unsigned>(sync_index), overflow ? "O;" : "")
      : std::snprintf(field, sizeof(field), ";CP=%x;SP=-1;%s", static_cast<unsigned>(clock_index),
                      overflow ? "O;" : "");
  if (suffix_length <= 0 || static_cast<size_t>(suffix_length) >= sizeof(field))
    return false;
  message.append(field, static_cast<size_t>(suffix_length));
  return true;
}

}  // namespace esphome::signalduino_ms