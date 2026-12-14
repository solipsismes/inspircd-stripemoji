// SPDX-License-Identifier: GPL-2.0-only
// Test-only event observer. Never install this fixture outside the networkless lab.
#include "inspircd.h"

class ModuleStripProbe final : public Module
{
    std::string action;

public:
    ModuleStripProbe()
        : Module(VF_NONE, "Isolated pre-message ordering test fixture.")
    {
    }

    void ReadConfig(ConfigStatus&) override
    {
        action = ServerInstance->Config->ConfValue("stripprobe")->getString("action");
        if (action == "fail")
            throw ModuleException(this, "Expected test initialization failure");
    }

    void Prioritize() override
    {
        ServerInstance->Modules.SetPriority(this, I_OnUserPreMessage,
            (action == "allow" || action == "deny") ? PRIORITY_BEFORE : PRIORITY_AFTER, "stripemoji");
    }

    ModResult OnUserPreMessage(User* user, MessageTarget&, MessageDetails& details) override
    {
        if (!IS_LOCAL(user))
            return MOD_RES_PASSTHRU;
        std::string order;
        const auto& handlers = ServerInstance->Modules.EventHandlers[I_OnUserPreMessage];
        for (auto it = handlers.rbegin(); it != handlers.rend(); ++it)
            order.append(" ").append((*it)->ModuleFile);
        user->WriteNotice("PROBE {}{}", details.text.size(), order);
        if (action == "allow")
            return MOD_RES_ALLOW;
        if (action == "deny")
        {
            details.echo = false;
            return MOD_RES_DENY;
        }
        if (action == "mutate")
            details.text.append("😀");
        if (action == "original")
            details.echo_original = true;
        return MOD_RES_PASSTHRU;
    }
};

MODULE_INIT(ModuleStripProbe)
