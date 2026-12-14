// SPDX-License-Identifier: GPL-2.0-only
#pragma once

#include <string>
#include <string_view>

namespace stripemoji
{
enum class Outcome { Unchanged, Changed, Empty, Ambiguous };
enum class Reason { None, Whitespace, Url, RecombinedUtf8, NewSequence, Formatting, Fantasy, Resource };

struct Result
{
    Outcome outcome = Outcome::Unchanged;
    Reason reason = Reason::None;
    // Owned, and populated only for Changed. Unchanged leaves the caller's bytes in place.
    std::string replacement;
};

// Length-delimited payload, without protocol framing.
[[nodiscard]] Result filter(std::string_view body) noexcept;

// Standalone policies. Only supply a prefix for a channel with active fantasy aliases.
[[nodiscard]] bool potential_fantasy(std::string_view body, std::string_view prefix) noexcept;

enum class Command { Privmsg, Notice, Other };
[[nodiscard]] Result message(std::string_view text, Command command, bool eligible,
                             std::string_view fantasy_prefix = {}) noexcept;
}
