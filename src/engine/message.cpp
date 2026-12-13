// SPDX-License-Identifier: GPL-2.0-only
#include "filter.h"

namespace stripemoji
{
namespace
{
Result framed(std::string_view text, Command command) noexcept
{
    if (text.find('\x01') == std::string_view::npos)
        return filter(text);

    // Only a single, optionally unterminated PRIVMSG ACTION is editable.
    constexpr std::string_view action = "ACTION";
    if (command != Command::Privmsg || text.front() != '\x01' || text.size() < 8 || text[7] != ' ')
        return {};
    for (size_t i = 0; i < action.size(); ++i)
        if (text[i+1] != action[i] && text[i+1] != action[i] + ('a' - 'A'))
            return {};
    const size_t end = text.size() - (text.back() == '\x01');
    const size_t start = text.find_first_not_of(' ', 7);
    if (start >= end || text.find('\x01', start) < end)
        return {};

    Result result = filter(text.substr(start, end - start));
    if (result.outcome == Outcome::Changed)
    {
        try
        {
            result.replacement.insert(0, text.data(), start);
            if (end < text.size())
                result.replacement.push_back('\x01');
        }
        catch (...)
        {
            return {Outcome::Ambiguous, Reason::Resource, {}};
        }
    }
    return result;
}
}

Result message(std::string_view text, Command command, bool eligible,
               std::string_view fantasy_prefix) noexcept
{
    if (!eligible || command == Command::Other)
        return {};

    // The alias hook sees the full message, including any CTCP wrapper.
    Result result = framed(text, command);
    if (command == Command::Privmsg && result.outcome == Outcome::Changed &&
        (potential_fantasy(text, fantasy_prefix) ||
         potential_fantasy(result.replacement, fantasy_prefix)))
        return {Outcome::Ambiguous, Reason::Fantasy, {}};
    return result;
}
}
