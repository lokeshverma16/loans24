import {
  BarChart,
  LineChart,
  Callout,
  Card,
  CardHeader,
  CardBody,
  Divider,
  Grid,
  H1,
  H2,
  Pill,
  Row,
  Stack,
  Stat,
  Table,
  Text,
} from "cursor/canvas";

// ── Embedded decision data ─────────────────────────────────────────────────

const arj001 = {
  id: "ARJ_001",
  cibil: 628,
  loanInr: "₹75,000",
  tenure: "24 mo",
  confidence: 0.72,
  decision: "CONDITIONAL_APPROVAL",
  scores: { cashFlow: 1.0, obligation: 0.3, incomeStability: 0.8775, bureau: 0.6978 },
  weightedContribs: { cashFlow: 0.35, obligation: 0.09, incomeStability: 0.1755, bureau: 0.1047 },
  riskFlags: [
    "CIBIL 628 below standard threshold",
    "Single delinquency 18 mo ago (resolved)",
    "High verified DTI",
  ],
  positiveSignals: [
    "Stable income ~₹53k/mo",
    "3 recurring retainer clients",
    "Income trend stable",
    "No undisclosed obligations",
    "Verified DTI 52.38%",
  ],
  reasoning:
    "Bureau score 628 treated as a weighted signal — single delinquency 18 months ago, fully resolved. Cash Flow: ₹53.7k/mo stable across 3 identified retainer clients over 14 months. Obligation Agent: no undisclosed EMIs detected, verified DTI 52.38%. Weighted confidence 0.72 → CONDITIONAL_APPROVAL. Recommended action: request freelance contract documentation.",
};

const arjReject = {
  id: "ARJ_REJECT_001",
  cibil: 580,
  loanInr: "₹2,00,000",
  tenure: "24 mo",
  confidence: 0.24,
  decision: "HUMAN_REVIEW",
  scores: { cashFlow: 0.1723, obligation: 0.15, incomeStability: 0.48, bureau: 0.2444 },
  weightedContribs: { cashFlow: 0.0603, obligation: 0.045, incomeStability: 0.096, bureau: 0.0367 },
  riskFlags: [
    "CIBIL 580 below standard threshold",
    "Undisclosed obligations: HDFC + Bajaj EMIs (₹16k/mo)",
    "Verified DTI 125.35% — unsustainable",
  ],
  positiveSignals: [
    "Income trend slightly growing",
    "Some client activity across 14 months",
  ],
  reasoning:
    "Bureau score 580 with 1 open delinquency. Cash Flow: ₹39.4k/mo average but highly irregular — gig-by-gig, no recurring clients. Obligation Agent: ₹16k/mo in HDFC + Bajaj EMIs not declared, verified DTI 125.35%. Weighted confidence 0.24 → HUMAN_REVIEW. Route to underwriter with AI brief.",
};

// ── Monthly income: 14 months Mar 2025 – Apr 2026 (₹ thousands) ───────────

const months = [
  "Mar", "Apr", "May", "Jun", "Jul", "Aug",
  "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr",
];

// ARJ_001: 3 stable retainers each month
const arj001Income = [52.5, 56.6, 54.2, 55.1, 51.9, 52.7, 55.2, 51.7, 51.5, 56.8, 52.2, 55.3, 53.7, 52.2];

// ARJ_REJECT_001: irregular single-project gigs
const arjRejectIncome = [15, 65, 22, 58, 18, 61, 27, 44, 16, 63, 31, 52, 19, 60];

// ── Agent score comparison ─────────────────────────────────────────────────

const agentLabels = ["Cash Flow (35%)", "Obligation (30%)", "Income Stability (20%)", "Bureau (15%)"];
const arj001Scores = [1.0, 0.3, 0.88, 0.7];
const arjRejectScores = [0.17, 0.15, 0.48, 0.24];

// ── Weighted contribution bars (what actually drives the final score) ──────

const arj001Contribs = [0.35, 0.09, 0.18, 0.1];
const arjRejectContribs = [0.06, 0.045, 0.096, 0.037];

export default function Loans24DecisionViewer() {
  return (
    <Stack gap={28} style={{ padding: 28, maxWidth: 980, margin: "0 auto" }}>

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <Stack gap={6}>
        <H1>Loans24 — Underwriting Decision Review</H1>
        <Text tone="secondary">
          Two-borrower comparison · 14-month Account Aggregator analysis · Bureau score weighted at 15%, not a hard gate
        </Text>
      </Stack>

      {/* ── Top stats ──────────────────────────────────────────────────── */}
      <Grid columns={4} gap={16}>
        <Stat value="0.72" label="ARJ_001 Confidence" tone="success" />
        <Stat value="0.24" label="ARJ_REJECT Confidence" tone="danger" />
        <Stat value="₹75k" label="ARJ_001 Loan Request" />
        <Stat value="₹2,00k" label="ARJ_REJECT Loan Request" />
      </Grid>

      <Divider />

      {/* ── Borrower comparison table ───────────────────────────────────── */}
      <H2>Borrower Profiles</H2>
      <Table
        headers={["", "ARJ_001", "ARJ_REJECT_001"]}
        rows={[
          ["CIBIL Score", "628", "580"],
          ["Employment", "Freelancer", "Freelancer"],
          ["Loan Requested", "₹75,000", "₹2,00,000"],
          ["Declared Obligations", "None", "None  (undisclosed: ₹16k/mo EMIs)"],
          ["Delinquencies", "1 · 18 mo ago · resolved", "1 · 4 mo ago · open"],
          ["Stage 1 Gates", "All PASS", "All PASS"],
          ["Confidence Score", "0.72", "0.24"],
          ["Decision", "CONDITIONAL_APPROVAL", "HUMAN_REVIEW"],
        ]}
        rowTone={[
          undefined, undefined, undefined,
          "warning",
          "warning",
          undefined, undefined, undefined,
        ]}
      />

      <Divider />

      {/* ── Agent scores ───────────────────────────────────────────────── */}
      <H2>Agent Score Comparison  (raw 0 – 1)</H2>
      <Text tone="secondary" size="small">
        Each agent scores independently. Weights shown in the label combine into the confidence score.
      </Text>
      <BarChart
        categories={agentLabels}
        series={[
          { name: "ARJ_001", data: arj001Scores, tone: "success" },
          { name: "ARJ_REJECT_001", data: arjRejectScores, tone: "danger" },
        ]}
        height={240}
      />

      {/* ── Weighted contributions ─────────────────────────────────────── */}
      <H2>Weighted Contribution to Final Score</H2>
      <Text tone="secondary" size="small">
        Raw score × agent weight. These bars sum to the confidence score (0.72 vs 0.24).
      </Text>
      <BarChart
        categories={agentLabels}
        series={[
          { name: "ARJ_001", data: arj001Contribs, tone: "success" },
          { name: "ARJ_REJECT_001", data: arjRejectContribs, tone: "danger" },
        ]}
        stacked
        height={180}
      />

      <Divider />

      {/* ── Monthly income ─────────────────────────────────────────────── */}
      <H2>Monthly Income — 14 Months  (₹ thousands)</H2>
      <Text tone="secondary" size="small">
        ARJ_001: three recurring client retainers, predictable each month.  ·  ARJ_REJECT_001: single-project gigs, high variance.
      </Text>
      <LineChart
        categories={months}
        series={[
          { name: "ARJ_001 — stable retainers", data: arj001Income, tone: "success" },
          { name: "ARJ_REJECT_001 — irregular gigs", data: arjRejectIncome, tone: "warning" },
        ]}
        height={280}
        fill
        valueSuffix="k"
      />

      <Divider />

      {/* ── Risk flags & signals ───────────────────────────────────────── */}
      <H2>Risk Flags & Positive Signals</H2>
      <Grid columns={2} gap={16}>
        <Card>
          <CardHeader trailing={<Pill tone="success" active size="sm">CONDITIONAL</Pill>}>
            ARJ_001
          </CardHeader>
          <CardBody>
            <Stack gap={14}>
              <Stack gap={6}>
                <Text weight="semibold" size="small">Risk Flags</Text>
                {arj001.riskFlags.map((f, i) => (
                  <Text key={i} tone="secondary" size="small">— {f}</Text>
                ))}
              </Stack>
              <Divider />
              <Stack gap={6}>
                <Text weight="semibold" size="small">Positive Signals</Text>
                {arj001.positiveSignals.map((s, i) => (
                  <Text key={i} tone="secondary" size="small">+ {s}</Text>
                ))}
              </Stack>
            </Stack>
          </CardBody>
        </Card>

        <Card>
          <CardHeader trailing={<Pill tone="warning" active size="sm">HUMAN REVIEW</Pill>}>
            ARJ_REJECT_001
          </CardHeader>
          <CardBody>
            <Stack gap={14}>
              <Stack gap={6}>
                <Text weight="semibold" size="small">Risk Flags</Text>
                {arjReject.riskFlags.map((f, i) => (
                  <Text key={i} tone="secondary" size="small">— {f}</Text>
                ))}
              </Stack>
              <Divider />
              <Stack gap={6}>
                <Text weight="semibold" size="small">Positive Signals</Text>
                {arjReject.positiveSignals.map((s, i) => (
                  <Text key={i} tone="secondary" size="small">+ {s}</Text>
                ))}
              </Stack>
            </Stack>
          </CardBody>
        </Card>
      </Grid>

      <Divider />

      {/* ── Engine reasoning ───────────────────────────────────────────── */}
      <H2>Engine Reasoning</H2>
      <Callout tone="success" title="ARJ_001 — Conditional Approval">
        {arj001.reasoning}
      </Callout>
      <Callout tone="warning" title="ARJ_REJECT_001 — Human Review">
        {arjReject.reasoning}
      </Callout>

      <Text tone="tertiary" size="small">
        All scores are deterministic outputs from the Loans24 engine. Bureau weight 15%. AA pull 14 months.
        This is a demo prototype — not production credit policy or legal advice.
      </Text>

    </Stack>
  );
}
