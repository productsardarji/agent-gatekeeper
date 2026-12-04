# Problem, why, approach

**The problem.** AI agents act faster and at a bigger scale than people. A rogue one (a stolen token, a hijacked agent, a buggy loop, or one probing for open doors) can read thousands of customer records or try to move money before anyone reads a log.

**Why I chose it.** Every platform that lets agents in, its own or its partners', has to answer "how do we know one has gone rogue?", and blocking too much hurts good partners as much as blocking too little hurts customers.

**My approach.** Six layers every call passes through: its own identity, a gateway that knows if the agent is paused, an MCP server that only shows the agent its own tools, a guardrail that holds large payouts for a person, seven plain detection rules per 10-minute window, and a response ladder (slow, pause, revoke) matched to how serious the signal is. The demo plays four attacks and one busy good agent through those layers in DuckDB in the browser, with the same SQL tested in Python. The two lessons: least privilege stops what detection catches too late, and a good agent is never blocked on volume alone.
