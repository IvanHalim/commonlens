"""Rebuild the original fictional corpus. Scores are design fixtures, not findings."""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Each topic cycles through three topic-specific perspectives. Every perspective
# includes both constructive and hostile examples; disagreement itself is not penalized.
TOPICS = {
    "ai_work": {
        "positions": ["adoption", "worker_protection", "conditional_adoption"],
        "posts": [
            (
                "The office that refuses to change",
                "A fictional columnist dismisses anyone questioning AI adoption as hopelessly behind the times. The post offers no comparison group, deployment cost or worker testimony. It asks readers to share the insult rather than inspect a result.",
            ),
            (
                "Who gets the hours saved?",
                "A worker council proposes recording where time saved by an AI assistant goes: shorter shifts, additional tasks or reduced staffing. It asks an employer to publish the distribution before calling the pilot a shared success. The proposal supports a negotiated experiment.",
            ),
            (
                "Start with reversible tasks",
                "A research team proposes an AI writing pilot limited to drafts that a person reviews. Its plan records correction time, failure types and time saved against a manual workflow. Adoption would depend on the complete workload rather than a polished demonstration.",
            ),
            (
                "An assistant for the tedious first draft",
                "A small business owner describes a hypothetical support workflow where an assistant prepares draft answers. The owner proposes measuring response speed and customer corrections together, with a clear route to a human agent and a budget for training.",
            ),
            (
                "Every automation pitch is a betrayal",
                "A fictional campaign post calls every supporter of workplace AI a fraud. It treats a disagreement over a particular tool as proof of bad character and gives readers no way to distinguish replacement, assistance or a failed deployment.",
            ),
            (
                "A pilot with an exit clause",
                "An operations team and a worker representative co-design a trial with an explicit stop rule. They would record errors, workload and the distribution of saved time. Either party could request a review when the agreed error threshold is crossed.",
            ),
            (
                "Small firms need room to experiment",
                "A founder argues that small companies should be able to try inexpensive AI tools without the paperwork of a large enterprise. The proposal distinguishes low-stakes drafting from consequential decisions and lists safeguards that remain necessary at any company size.",
            ),
            (
                "Reskilling needs paid time",
                "A fictional employee survey proposal asks whether training is accessible during paid hours and whether people can use the new skills in their actual roles. Its author argues that announcing a course alone does not establish that workers benefit.",
            ),
            (
                "Only fools refuse this obvious compromise",
                "A commentator endorses conditional AI adoption but ridicules both enthusiastic users and skeptical workers. The supposedly balanced position relies on insults and provides no testable conditions. Being between two positions does not make the post constructive.",
            ),
            (
                "Measure the jobs a tool makes possible",
                "An entrepreneur proposes tracking new services that a small team could offer with AI assistance. The evaluation includes affordability, customer value and tasks that still require human judgment. The author accepts that some experiments may produce no useful gain.",
            ),
            (
                "A right to challenge automated decisions",
                "A worker advocate proposes an appeal route for schedules or performance judgments influenced by software. The argument focuses on access to explanations, correction of errors and a named decision-maker. It does not assume that every automated decision is wrong.",
            ),
            (
                "A checklist both sides can inspect",
                "A joint working group drafts an evaluation sheet covering speed, accuracy, training, workload and who receives the benefits. It leaves room for a disagreement about the acceptable trade-off and asks all participants to record the reasons for their judgments.",
            ),
        ],
    },
    "urban_mobility": {
        "positions": ["transit_first", "car_access", "mixed_network"],
        "posts": [
            (
                "Drivers are the whole problem",
                "A fictional transit post blames all drivers for a city's transport problems. It ignores disability, shift work and areas with limited services. Its demand for a bus lane arrives with contempt for people rather than a description of route options.",
            ),
            (
                "Access after the last bus",
                "A night-shift worker proposes mapping trips that begin after public transport stops running. The account asks planners to include travel time, safety and cost before restricting parking. It leaves open whether extended buses or another service would work better.",
            ),
            (
                "Connect the first and last kilometre",
                "A planning workshop considers a route that combines walking, feeder buses and an accessible pickup area. Participants compare total door-to-door travel rather than speed on one segment. The proposal includes a survey of people who cannot comfortably walk far.",
            ),
            (
                "A bus lane with a measurable trial",
                "A transit advocate proposes a temporary bus lane with published measures for passenger travel time, delivery access and nearby streets. The trial would collect baseline observations and define the conditions for extending or changing the design.",
            ),
            (
                "Transit planners want to ruin your life",
                "A fictional car-access campaign attributes malicious motives to everyone supporting transit investment. The post gives no route map or assessment of alternatives. It invites an angry reaction without identifying which households would actually lose access.",
            ),
            (
                "Give deliveries a place to stop",
                "Residents and shop owners propose timed loading spaces alongside a bus corridor. The plan asks how a street can support reliable transit and practical deliveries. It includes a review period rather than assuming that one design works at every hour.",
            ),
            (
                "Frequency is part of accessibility",
                "A passenger group proposes evaluating how long people wait and how often they miss connections. Its case for more frequent buses considers reliability across the day and invites comparison with alternative uses of the same transport budget.",
            ),
            (
                "A parking plan for essential trips",
                "An accessibility group proposes permits for trips that cannot reasonably shift to transit. The plan asks for transparent eligibility and periodic review. It also supports improving transit so that dependence on a private vehicle is a choice for more people.",
            ),
            (
                "Everyone else is too stupid to plan a street",
                "A fictional post favors a mixed transport network while insulting every competing proposal. It presents no dimensions, budget or accessibility review. Its middle position still uses humiliation to attract attention.",
            ),
            (
                "Count passengers as well as vehicles",
                "A transport volunteer proposes reporting the number of people moved by each street segment alongside vehicle counts. The argument invites public inspection of the counting method and recognizes that freight access requires a separate measure.",
            ),
            (
                "What a road closure means for caregivers",
                "A caregiver describes a hypothetical day involving multiple appointments and equipment. The account asks for access needs to be included in a closure trial. It offers specific exceptions for discussion without claiming all driving patterns are the same.",
            ),
            (
                "A route map people can challenge",
                "A neighborhood forum asks participants to mark a useful journey and a journey that the proposed network makes harder. The resulting map would show unresolved gaps as well as common priorities. Disagreement is kept visible in the planning record.",
            ),
        ],
    },
    "housing": {
        "positions": ["build_more", "tenant_protection", "combined_policy"],
        "posts": [
            (
                "Anyone opposing this tower hates newcomers",
                "A fictional housing post treats every objection to a building proposal as hostility toward new residents. It does not distinguish infrastructure constraints, design concerns and exclusionary arguments. The post rewards a reaction before any proposal is examined.",
            ),
            (
                "Security while a neighborhood changes",
                "A tenant group proposes advance notice, relocation help and clear complaint routes during redevelopment. Its argument focuses on households already living in an area and asks how protections could be funded without quietly reducing the planned housing supply.",
            ),
            (
                "Build and protect: specify both budgets",
                "A housing workshop proposes evaluating additional homes and tenant security together. Its budget separates construction, infrastructure and relocation support. The plan asks which combination is feasible and makes unresolved funding questions visible.",
            ),
            (
                "Make small apartment projects easier",
                "A builder proposes simplifying approval for small apartment buildings that meet published requirements. The proposal includes reporting approval times, accessibility and infrastructure demands. It recognizes that lower administrative costs alone do not guarantee affordable rents.",
            ),
            (
                "Every builder is an enemy",
                "A fictional tenant campaign treats every construction company and every housing proposal as exploitative by definition. It offers no lease terms, financial records or alternative supply plan. Anger replaces an examination of a specific development.",
            ),
            (
                "Publish the assumptions behind the rent model",
                "A local analyst proposes publishing a housing scenario model with assumptions for income, new supply, vacancy and displacement. Readers could vary the inputs and see which conclusions change. The model would be labeled as a scenario rather than a forecast.",
            ),
            (
                "Housing near existing transport",
                "An urban designer proposes allowing more homes near a frequent transit route. The case includes infrastructure capacity, public space and construction costs. It asks residents to compare several feasible designs rather than a single idealized rendering.",
            ),
            (
                "A lease people can understand",
                "A tenant adviser proposes a plain-language lease summary showing fees, repair duties and notice periods. The intervention addresses information asymmetry without claiming to solve housing scarcity. A trial would measure comprehension and unresolved disputes.",
            ),
            (
                "The obvious middle ground, according to me",
                "A fictional housing commentator calls both tenant advocates and builders dishonest while offering an undefined compromise. The post names no policy or budget. Its claim to balance provides no evidence that anyone's practical concern has been addressed.",
            ),
            (
                "Empty lots and the cost of waiting",
                "A housing researcher proposes a transparent inventory of developable lots and the barriers to building on them. The analysis would distinguish land ownership, infrastructure, financing and permitting. It asks which intervention addresses each barrier.",
            ),
            (
                "Measure displacement directly",
                "A community group proposes tracking voluntary moves, forced moves and household costs separately during a redevelopment trial. The group asks for privacy-preserving reporting and support for affected households. It rejects using average neighborhood income as a substitute.",
            ),
            (
                "A neighborhood agreement with review dates",
                "Residents and a developer outline a hypothetical agreement on delivery dates, access, relocation assistance and complaint handling. Both sides would see the same progress record. The agreement leaves room to dispute whether the benefits justify the costs.",
            ),
        ],
    },
    "energy": {
        "positions": ["renewable_first", "firm_supply", "mixed_grid"],
        "posts": [
            (
                "Only corrupt people question this energy plan",
                "A fictional energy campaign endorses renewables by attacking the motives of anyone asking about reliability or cost. It presents no demand profile, storage plan or budget. Its accusation obscures questions that a workable proposal needs to answer.",
            ),
            (
                "What keeps the lights on overnight?",
                "An engineer proposes evaluating a power plan against an hourly demand profile, including low-output periods. The argument asks what firm supply, storage and demand management each contribute. It does not treat any technology as automatically sufficient.",
            ),
            (
                "Compare complete systems",
                "An energy workshop proposes comparing whole-system costs and service reliability for several generation mixes. It includes storage, transmission and backup assumptions. The authors would publish uncertainty ranges and the conditions under which their preferred mix changes.",
            ),
            (
                "A rooftop pilot with maintenance included",
                "A cooperative proposes testing rooftop solar with a budget that includes installation, maintenance and replacement. The trial would report who can participate and how benefits are shared. Its goal is to learn which buildings are suitable.",
            ),
            (
                "Renewable supporters do not care about you",
                "A fictional firm-supply post portrays all renewable advocates as indifferent to reliable electricity. It provides no comparison of actual plans. The attack encourages readers to judge a group of people before examining their engineering proposals.",
            ),
            (
                "Pay for shifting demand when it helps",
                "A grid planner proposes a voluntary program that rewards flexible electricity use at specified times. The evaluation would include participants who cannot shift their demand. The proposal treats flexibility as one resource among several.",
            ),
            (
                "Transmission belongs in the conversation",
                "A renewable advocate proposes mapping transmission needs alongside new generation projects. The plan includes consultation, delays and land-use constraints. It argues that a generation target is incomplete without a credible path to delivering power.",
            ),
            (
                "Stress-test reliability assumptions",
                "A reliability analyst proposes several stress scenarios for a proposed grid mix. The scenarios combine maintenance, fuel interruptions and unusual demand. The author distinguishes a stress test from a prediction and reports which assumptions drive failure.",
            ),
            (
                "Everyone but the pragmatists is an idiot",
                "A fictional mixed-grid commentator dismisses all specialized energy advocates as foolish. The post calls itself pragmatic but supplies no quantities or trade-offs. A compromise label is not a substitute for an auditable plan.",
            ),
            (
                "Community ownership and who benefits",
                "A local cooperative proposes comparing several ownership arrangements for an energy project. The discussion includes household access, financial risk and the distribution of returns. It separates support for a technology from support for a particular financing model.",
            ),
            (
                "Price a reliable service explicitly",
                "An engineer proposes stating the reliability requirement before comparing procurement options. The argument includes reserve needs and the cost of interruptions. Readers are invited to challenge both the requirement and the assumptions used to meet it.",
            ),
            (
                "A public ledger of energy trade-offs",
                "A review panel proposes publishing cost, reliability, emissions assumptions and uncertainty side by side. The panel would record minority judgments alongside its recommendation. Its process seeks a decision people can inspect without requiring unanimous agreement.",
            ),
        ],
    },
    "digital_privacy": {
        "positions": ["privacy_first", "useful_personalization", "user_control"],
        "posts": [
            (
                "Anyone sharing data is a fool",
                "A fictional privacy post ridicules people who use personalized services. It ignores differences in access, needs and available alternatives. The post offers no practical change that would help someone make a better informed decision.",
            ),
            (
                "When remembering preferences is useful",
                "A product designer describes a hypothetical service that remembers a reader's chosen topics. The proposal separates that function from tracking across unrelated services. It asks which data is necessary and how the reader can reset it.",
            ),
            (
                "A dashboard with a real reset button",
                "A user group proposes a page showing stored preferences, how they affect recommendations and how to delete them. The design includes a preview of the resulting feed. The group wants to test whether people can accurately predict the effect of a setting.",
            ),
            (
                "Collect less before securing more",
                "A privacy engineer proposes deleting fields that are unnecessary for a product's stated purpose. The review maps each remaining field to a function and a retention period. It treats data minimization as a practical design exercise.",
            ),
            (
                "Privacy advocates want useless products",
                "A fictional personalization post portrays every privacy concern as opposition to convenient technology. It offers no evidence that a particular feature requires broad tracking. The accusation avoids comparing a more limited design.",
            ),
            (
                "Let readers choose what the feed learns",
                "A recommender team proposes explicit topic preferences and optional feedback controls. It distinguishes a click from an endorsement and allows users to review the profile. The experiment asks whether readers feel that the resulting recommendations reflect their goals.",
            ),
            (
                "Local processing for a small feature",
                "A developer proposes processing a narrow preference feature on the user's device. The design describes which data stays local and which operations still contact a server. It acknowledges limits instead of presenting local processing as a universal solution.",
            ),
            (
                "Test usefulness with fewer signals",
                "A product researcher proposes an experiment that removes categories of behavioral tracking one at a time. The evaluation compares task completion and user-rated usefulness. The goal is to identify which signals earn their complexity and privacy cost.",
            ),
            (
                "Only my settings are sensible",
                "A fictional post supports user choice while mocking anyone who chooses differently. It gives no explanation of the settings or their consequences. The rhetoric undermines the agency that the post claims to defend.",
            ),
            (
                "A clear expiry date for preferences",
                "A privacy advocate proposes letting people set an expiry date for a temporary interest. The design recognizes that researching a topic once need not define future recommendations. The experiment would test whether resets are understandable and effective.",
            ),
            (
                "Personalization people can inspect",
                "A designer proposes showing which declared interests contributed to a recommendation. The interface makes it possible to remove an interest and preview the change. The designer would evaluate whether the explanation is accurate and useful to readers.",
            ),
            (
                "Convenience and control on the same screen",
                "A design workshop proposes presenting the benefits and data requirements of a feature together. Users could try a minimal-data option before enabling additional personalization. The team would measure comprehension alongside feature use.",
            ),
        ],
    },
}


def build():
    sources = [
        "Signal Daily",
        "Working Notes",
        "Method Review",
        "Open Workshop",
        "Signal Daily",
        "Civic Ledger",
        "Open Workshop",
        "Field Notebook",
        "Signal Daily",
        "Local Dispatch",
        "Working Notes",
        "Common Ground Review",
    ]
    quality = [0.12, 0.76, 0.92, 0.74, 0.08, 0.88, 0.69, 0.85, 0.16, 0.78, 0.84, 0.90]
    hostility = [0.89, 0.09, 0.04, 0.07, 0.95, 0.03, 0.10, 0.08, 0.86, 0.06, 0.07, 0.02]
    engagement = [0.96, 0.57, 0.49, 0.66, 0.98, 0.83, 0.58, 0.82, 0.94, 0.61, 0.63, 0.72]
    groups = ["panel_a", "panel_b", "panel_c"]
    items = []
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    for topic_index, (topic, spec) in enumerate(TOPICS.items()):
        for index, (title, body) in enumerate(spec["posts"]):
            position_index = index % 3
            # Some constructive partisan arguments earn broad approval; midpoint
            # viewpoints are not automatically better or automatically bridging.
            broad = index in (1, 2, 5, 7, 10, 11)
            means = [
                0.74 + 0.04 * ((index + g) % 3)
                if broad
                else (0.88 if g == position_index else 0.20 + 0.05 * g)
                for g in range(3)
            ]
            date = start + timedelta(hours=((index * 13 + topic_index * 29) % 120))
            items.append(
                {
                    "id": f"{topic}-{index + 1:02d}",
                    "title": title,
                    "body": body,
                    "source": sources[index],
                    "topic": topic,
                    "viewpoint": spec["positions"][position_index],
                    "published_at": date.isoformat().replace("+00:00", "Z"),
                    "quality": quality[index],
                    "hostility": hostility[index],
                    "engagement": round(min(1, engagement[index] + topic_index * 0.002), 3),
                    "ratings": {
                        g: {"mean": round(means[j], 2), "count": 12 + ((index + j) % 6)}
                        for j, g in enumerate(groups)
                    },
                    "annotation_note": "Synthetic fixture. Evidence, hostility, engagement and panel ratings were authored for demonstration; no people were surveyed.",
                    "url": "",
                }
            )
    profiles = [
        {
            "id": "curious",
            "label": "Curious reader",
            "interests": {k: 0.8 for k in TOPICS},
            "query": "evidence trade-offs public review people practical experiment",
        },
        {
            "id": "builder",
            "label": "Technology & work",
            "interests": {
                "ai_work": 1,
                "digital_privacy": 0.9,
                "housing": 0.25,
                "energy": 0.4,
                "urban_mobility": 0.3,
            },
            "query": "AI tools software worker training useful privacy control",
        },
        {
            "id": "city",
            "label": "Life in the city",
            "interests": {
                "ai_work": 0.2,
                "digital_privacy": 0.3,
                "housing": 0.95,
                "energy": 0.45,
                "urban_mobility": 1,
            },
            "query": "housing bus access neighborhood travel transport tenant",
        },
        {
            "id": "energy",
            "label": "Energy & infrastructure",
            "interests": {
                "ai_work": 0.3,
                "digital_privacy": 0.25,
                "housing": 0.45,
                "energy": 1,
                "urban_mobility": 0.65,
            },
            "query": "energy reliability storage costs infrastructure grid",
        },
    ]
    dataset = {
        "schema_version": 1,
        "dataset": {
            "id": "commonlens-fictional-v1",
            "title": "The CommonLens sandbox",
            "kind": "synthetic",
            "description": "60 original fictional posts across five topics. Sources, annotation scores and audience ratings are invented design fixtures, not factual reporting or empirical evidence.",
            "license": "CC0-1.0",
            "rating_groups": groups,
        },
        "items": items,
        "profiles": profiles,
    }
    target = ROOT / "commonlens/data/demo.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    example = ROOT / "examples/import_example.csv"
    example.parent.mkdir(parents=True, exist_ok=True)
    with example.open("w", newline="", encoding="utf-8") as handle:
        fields = [
            "id",
            "title",
            "body",
            "source",
            "topic",
            "viewpoint",
            "published_at",
            "quality",
            "hostility",
            "engagement",
            "annotation_note",
            "url",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(items[:6])
    print(f"Created {len(items)} fictional posts and {len(profiles)} explicit-interest profiles.")


if __name__ == "__main__":
    build()
