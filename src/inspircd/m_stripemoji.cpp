// SPDX-License-Identifier: GPL-2.0-only
#include "inspircd.h"
#include "modules/ircv3_replies.h"
#include "filter.h"

class ModuleStripEmoji final : public Module
{
    IRCv3::Replies::Fail fail;
    IRCv3::Replies::CapReference replies;
    std::string prefix;

    void Report(LocalUser* user, stripemoji::Reason reason)
    {
        if (reason == stripemoji::Reason::Whitespace)
        {
            user->WriteNumeric(ERR_NOTEXTTOSEND, "No text to send");
            return;
        }
        const auto* command = ServerInstance->Parser.GetHandler("PRIVMSG");
        if (reason == stripemoji::Reason::Url)
            fail.SendIfCap(user, replies, command, "STRIPEMOJI_URL",
                "Message blocked because emoji removal would change a URL.");
        else
            fail.SendIfCap(user, replies, command, "STRIPEMOJI_UNSAFE",
                "Message blocked because emoji removal would be ambiguous.");
    }

public:
    ModuleStripEmoji()
        : Module(VF_NONE, "Removes emoji from local chat messages.")
        , fail(this)
        , replies(this)
    {
    }

    void ReadConfig(ConfigStatus&) override
    {
        // Mirror m_alias even when it is loaded after this module.
        const auto& tag = ServerInstance->Config->ConfValue("fantasy");
        prefix = tag->getString("prefix", "!", 1, ServerInstance->Config->Limits.MaxLine);
    }

    void Prioritize() override
    {
        ServerInstance->Modules.SetPriority(this, I_OnUserPreMessage, PRIORITY_FIRST);
    }

    ModResult OnUserPreMessage(User* source, MessageTarget& target, MessageDetails& details) noexcept override
    {
        auto* local = IS_LOCAL(source);
        if (!local || (target.type == MessageTarget::TYPE_USER && target.Get<User>()->server->IsService()))
            return MOD_RES_PASSTHRU;

        using namespace stripemoji;
        const bool notice = details.type == MessageType::NOTICE;
        auto reason = Reason::Resource;
        try
        {
            std::string_view fantasy;
            if (!notice && target.type == MessageTarget::TYPE_CHANNEL && ServerInstance->Modules.Find("alias"))
                fantasy = prefix;

            auto result = message(details.text, notice ? stripemoji::Command::Notice : stripemoji::Command::Privmsg,
                true, fantasy);
            if (result.outcome == Outcome::Unchanged)
                return MOD_RES_PASSTHRU;
            if (result.outcome == Outcome::Changed)
            {
                details.text.swap(result.replacement);
                return MOD_RES_PASSTHRU;
            }
            reason = result.reason;
        }
        catch (...)
        {
            // Keep the original text private and deny even if the lookup failed.
        }

        details.echo = false;
        if (!notice)
        {
            try
            {
                Report(local, reason);
            }
            catch (...)
            {
                // A failed diagnostic must never turn a denial into delivery.
            }
        }
        return MOD_RES_DENY;
    }
};

MODULE_INIT(ModuleStripEmoji)
