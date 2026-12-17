from test_dashboard import url
from test_period_reports import Client


def test_chat(url):
    client = Client(url, "2026-11")

    def ask(question, expected):
        client.act("chat", text=question)
        answer = client.state["chat"][-1]["answer"]
        assert expected in answer, answer

    ask("Retrieve Q3 data for Project Alpha.", "Q3 2026")
    ask("Show Project Beta's worklogs.", "+64 hours")
    ask("What information is missing for Project Beta in Q4?", "customer acceptance")
    ask("Show overdue tickets for Project Gamma.", "1 overdue")
    ask("Prepare the Q1 portfolio margin report.", "Draft v1")
    assert Client(url, "2026-Q1").state["reports"][0]["status"] == "draft"
    ask("Show the latest EVM position.", "November 2026")
    ask("Show Q1 and Q4 for Beta", "Please choose")
    ask("Project Delta worklogs", "Please choose")
    ask("Compare Project Alpha and Project Delta", "Please choose")
