#pragma once

#include <cstdint>
#include <span>
#include <string>
#include <vector>

#include "esphome/components/remote_base/remote_base.h"
#include "esphome/core/automation.h"
#include "esphome/core/component.h"

namespace esphome::signalduino_ms {

static constexpr uint32_t SIGNALDUINO_MS_COMPONENT_VERSION = 1;

using MSMessageTrigger = Trigger<std::string>;

class SignalDuinoMSComponent final : public Component, public remote_base::RemoteReceiverListener {
 public:
  bool on_receive(remote_base::RemoteReceiveData data) override;
  void add_message_trigger(Trigger<std::string> *trigger) { this->triggers_.push_back(trigger); }

 protected:
  bool format_message_(std::span<const int32_t> timings, std::string &message) const;

  std::vector<Trigger<std::string> *> triggers_;
};

}  // namespace esphome::signalduino_ms