import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  Clipboard,
  ChevronDown,
  FileText,
  Languages,
  Loader2,
  MessageCircle,
  Pencil,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { api } from "../services/api";
import MessagePreview from "../components/MessagePreview";
import "../App.css";

const STEPS = ["Generate", "Translate", "Personalize", "Tone", "Review", "Approve"];
const LANGUAGES = [
  "Hindi",
  "Kannada",
  "Tamil",
  "Telugu",
  "Marathi",
  "Bengali",
  "Gujarati",
  "Malayalam",
  "Punjabi",
  "Urdu",
];
const initialForm = {
  campaign_type: "awareness",
  topic: "",
  audience: "Local families and community members",
  tone: "friendly",
  length: "SMS short",
  channel: "SMS",
  key_points: "",
};

function getError(error) {
  const detail = error.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || "Invalid input").join(", ");
  }
  return typeof detail === "string" ? detail : error.message || "Request failed.";
}

function campaignType(value) {
  const normalized = (value || "").toLowerCase();
  if (normalized.includes("emergency")) return "emergency alert";
  if (normalized.includes("educat")) return "education";
  if (normalized.includes("announc")) return "announcement";
  return "awareness";
}

export default function ContentStudio() {
  const [searchParams] = useSearchParams();
  const [campaigns, setCampaigns] = useState([]);
  const [segments, setSegments] = useState([]);
  const [selectedCampaign, setSelectedCampaign] = useState(
    searchParams.get("campaign_id") || "",
  );
  const [audienceMembers, setAudienceMembers] = useState([]);
  const [selectedRecipient, setSelectedRecipient] = useState("");
  const [recipient, setRecipient] = useState({
    name: "",
    city: "",
    age: "",
    occupation: "",
    language: "English",
    role: "",
  });
  const [form, setForm] = useState(initialForm);
  const [step, setStep] = useState(0);
  const [contentId, setContentId] = useState(null);
  const [contentStatus, setContentStatus] = useState(null);
  const messageEditorRef = useRef(null);
  const [message, setMessage] = useState("");
  const [smsShortenedMessage, setSmsShortenedMessage] = useState(null);
  const [history, setHistory] = useState([]);
  const [editingHistoryId, setEditingHistoryId] = useState(null);
  const [historyTitle, setHistoryTitle] = useState("");
  const [selectedLanguages, setSelectedLanguages] = useState([]);
  const [translations, setTranslations] = useState([]);
  const [variants, setVariants] = useState([]);
  const [campaignContentItems, setCampaignContentItems] = useState([]);
  const [expandedApprovalContentIds, setExpandedApprovalContentIds] = useState([]);
  const [selectedCampaignFixes, setSelectedCampaignFixes] = useState({});
  const [preview, setPreview] = useState("");
  const [toneResult, setToneResult] = useState(null);
  const [improvedText, setImprovedText] = useState("");
  const [reviewResult, setReviewResult] = useState(null);
  const [reviewIsStale, setReviewIsStale] = useState(false);
  const [toneIsStale, setToneIsStale] = useState(false);
  const [selectedFixes, setSelectedFixes] = useState([]);
  const [appliedFixes, setAppliedFixes] = useState([]);
  const [approvalHistory, setApprovalHistory] = useState([]);
  const [approvalComment, setApprovalComment] = useState("");
  const [templateName, setTemplateName] = useState("");
  const [loadingAction, setLoadingAction] = useState("");
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const selectedCampaignData = useMemo(
    () => campaigns.find((item) => String(item.id) === selectedCampaign),
    [campaigns, selectedCampaign],
  );
  const campaignSegments = useMemo(() => {
    const selectedIds = new Set(
      (selectedCampaignData?.target_segments || []).map(Number),
    );
    return segments.filter((segment) => selectedIds.has(Number(segment.id)));
  }, [segments, selectedCampaignData]);
  const segmentsText = campaignSegments.map((segment) => segment.name).join("\n");
  const currentHistoryItem = history.find((item) => item.id === contentId);
  const activeContentStatus = contentStatus || currentHistoryItem?.status || "Draft";
  const compactApprovalHistory = useMemo(
    () =>
      approvalHistory.reduce((groups, item) => {
        const previous = groups[groups.length - 1];
        if (
          previous &&
          previous.action === item.action &&
          previous.comment === item.comment &&
          previous.campaign_content_id === item.campaign_content_id
        ) {
          previous.count += 1;
        } else {
          groups.push({ ...item, count: 1 });
        }
        return groups;
      }, []),
    [approvalHistory],
  );
  const smsLimit = form.channel === "SMS" ? 160 : null;
  const fixableReviewIssues = (reviewResult?.issues || [])
    .map((issue, index) => ({ issue, index }))
    .filter(({ issue }) =>
      Boolean(issue.suggested_fix || issue.critical || issue.excerpt),
    );
  const availableFixes = fixableReviewIssues.filter(
    ({ index }) => !appliedFixes.includes(index),
  );
  const selectedAvailableFixes = availableFixes.filter(({ index }) =>
    selectedFixes.includes(index),
  );

  useEffect(() => {
    async function loadLists() {
      try {
        const [campaignResponse, audienceResponse, segmentResponse] = await Promise.all([
          api.get("/api/campaigns/"),
          api.get("/api/audience/", { params: { page: 1, page_size: 50 } }),
          api.get("/api/segments/", { params: { page: 1, page_size: 100 } }),
        ]);
        const campaignList = Array.isArray(campaignResponse.data) ? campaignResponse.data : [];
        setCampaigns(campaignList);
        setAudienceMembers(Array.isArray(audienceResponse.data) ? audienceResponse.data : []);
        const segmentData = segmentResponse.data;
        setSegments(
          Array.isArray(segmentData)
            ? segmentData
            : segmentData.segments || segmentData.items || [],
        );
      } catch (requestError) {
        setError(getError(requestError));
      }
    }
    loadLists();
  }, []);

  function handleCampaignChange(value) {
    setSelectedCampaign(value);
    setSelectedCampaignFixes({});
    setExpandedApprovalContentIds([]);
    const campaign = campaigns.find((item) => String(item.id) === value);
    setForm((current) => ({
      ...current,
      campaign_type: campaign ? campaignType(campaign.campaign_type) : current.campaign_type,
      topic: "",
    }));
  }

  useEffect(() => {
    let active = true;
    api
      .get("/ai/history")
      .then((response) => {
        if (active) setHistory(Array.isArray(response.data) ? response.data : []);
      })
      .catch((requestError) => {
        if (active) setError(getError(requestError));
      });
    return () => {
      active = false;
    };
  }, [contentId]);

  async function refreshHistory() {
    try {
      const response = await api.get("/ai/history");
      setHistory(Array.isArray(response.data) ? response.data : []);
    } catch (requestError) {
      setError(getError(requestError));
    }
  }

  useEffect(() => {
    if (!selectedCampaign) return undefined;
    let active = true;
    api
      .get(`/campaigns/${selectedCampaign}/content`)
      .then((response) => {
        if (active) setCampaignContentItems(Array.isArray(response.data) ? response.data : []);
      })
      .catch((requestError) => {
        if (active) setError(getError(requestError));
      });
    return () => {
      active = false;
    };
  }, [selectedCampaign]);

  useEffect(() => {
    if (!toast) return undefined;
    const timeout = window.setTimeout(() => setToast(""), 2800);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  function updateForm(event) {
    const { name, value } = event.target;
    setForm((current) => ({
      ...current,
      [name]: value,
      ...(name === "channel"
        ? { length: value === "Email" ? "email long" : "SMS short" }
        : {}),
    }));
  }

  function updateEditorMessage(value) {
    setMessage(value);
    setReviewIsStale(Boolean(reviewResult));
    setToneIsStale(Boolean(toneResult));
  }

  function notify(text) {
    setToast(text);
  }

  async function runAction(name, operation, successMessage) {
    setLoadingAction(name);
    setError("");
    try {
      const result = await operation();
      if (successMessage) notify(successMessage);
      return result;
    } catch (requestError) {
      setError(getError(requestError));
      return null;
    } finally {
      setLoadingAction("");
    }
  }

  function generationPayload() {
    return {
      campaign_type: form.campaign_type,
      topic: form.topic,
      audience: form.audience,
      tone: form.tone,
      length: form.length,
      channel: form.channel,
      key_points: form.key_points
        .split("\n")
        .map((point) => point.trim())
        .filter(Boolean),
      campaign_id: selectedCampaign ? Number(selectedCampaign) : null,
    };
  }

  async function generateMessage() {
    if (!form.topic.trim()) {
      setError("Add a topic before generating a message.");
      return;
    }
    const response = await runAction(
      "generate",
      () => api.post("/ai/generate", generationPayload(), { timeout: 120000 }),
      "Draft generated",
    );
    if (!response) return;
    setContentId(response.data.id);
    setContentStatus("Draft");
    setMessage(response.data.message);
    setSmsShortenedMessage(response.data.sms_shortened ? response.data.message : null);
    await refreshHistory();
    setToneResult(null);
    setImprovedText("");
    setReviewResult(null);
    setReviewIsStale(false);
    setToneIsStale(false);
    setSelectedFixes([]);
    setAppliedFixes([]);
    setApprovalHistory([]);
    setStep(0);
  }

  async function runFullPipeline() {
    if (!selectedCampaign) {
      setError("Select a campaign to run the complete pipeline.");
      return;
    }
    if (!form.topic.trim()) {
      setError("Add a topic before running the pipeline.");
      return;
    }
    const response = await runAction(
      "pipeline",
      () =>
        api.post(
          `/campaigns/${selectedCampaign}/content/pipeline`,
          {
            ...generationPayload(),
            target_languages: selectedLanguages,
            segments: segmentsText
              .split("\n")
              .map((segment) => segment.trim())
              .filter(Boolean),
            language: "English",
          },
          { timeout: 120000 },
        ),
      "Full content pipeline completed",
    );
    if (!response) return;
    const result = response.data;
    setContentId(result.content_id);
    setContentStatus(result.review?.can_approve ? "Draft" : "Needs Changes");
    await refreshHistory();
    setMessage(result.generated.message);
    setSmsShortenedMessage(result.generated.sms_shortened ? result.generated.message : null);
    setTranslations(result.translations || []);
    setVariants(result.variants || []);
    setCampaignContentItems(result.content_items || []);
    setExpandedApprovalContentIds([]);
    setSelectedCampaignFixes({});
    setToneResult(result.tone);
    setToneIsStale(false);
    setReviewResult(result.review);
    setReviewIsStale(false);
    setSelectedFixes([]);
    setAppliedFixes([]);
    setStep(5);
  }

  async function translateAll(forceRefresh = false) {
    if (!message.trim()) {
      setError("Generate or write a message before translating.");
      return;
    }
    if (!selectedLanguages.length) {
      setError("Choose at least one target language.");
      return;
    }
    const response = await runAction(
      "translate",
      () =>
        api.post(
          "/ai/translate/bulk",
          {
            text: message,
            target_languages: selectedLanguages,
            campaign_id: selectedCampaign ? Number(selectedCampaign) : null,
            force_refresh: forceRefresh,
          },
          { timeout: 120000 },
        ),
      "Translations ready",
    );
    if (response) setTranslations(response.data.translations || []);
  }

  function toggleLanguage(language) {
    setSelectedLanguages((languages) =>
      languages.includes(language)
        ? languages.filter((item) => item !== language)
        : [...languages, language],
    );
  }

  function toggleApprovalContent(itemId) {
    setExpandedApprovalContentIds((current) =>
      current.includes(itemId)
        ? current.filter((id) => id !== itemId)
        : [...current, itemId],
    );
  }

  async function saveTranslation(translation) {
    const response = await runAction(
      `translation-${translation.id}`,
      () =>
        api.put(`/ai/translations/${translation.id}`, {
          text: translation.text,
        }),
      "Translation marked reviewed",
    );
    if (response) {
      setTranslations((items) =>
        items.map((item) =>
          item.id === translation.id
            ? { ...item, status: response.data.status }
            : item,
        ),
      );
    }
  }

  async function markTranslationApproved(translation) {
    const response = await runAction(
      `approve-translation-${translation.id}`,
      () =>
        api.patch(`/ai/translations/${translation.id}/status`, {
          status: "Approved",
        }),
      "Translation approved",
    );
    if (response) {
      setTranslations((items) =>
        items.map((item) =>
          item.id === translation.id ? { ...item, status: "Approved" } : item,
        ),
      );
    }
  }

  async function generateVariants() {
    if (!contentId || !selectedCampaign) {
      setError("Generate content and select a campaign before creating variants.");
      return;
    }
    const segmentNames = campaignSegments.map((segment) => segment.name);
    if (!segmentNames.length) {
      setError("Select audience segments in the campaign before generating variants.");
      return;
    }
    const response = await runAction(
      "variants",
      () =>
        api.post(
          "/ai/personalize/variants",
          {
            campaign_id: Number(selectedCampaign),
            base_message: message,
            segments: segmentNames,
            language: "English",
          },
          { timeout: 120000 },
        ),
      "Segment variants generated",
    );
    if (response) setVariants(response.data.variants || []);
  }

  async function regenerateVariant(variant) {
    const response = await runAction(
      `regenerate-variant-${variant.id || variant.segment}`,
      () =>
        api.post(
          "/ai/personalize/variants",
          {
            campaign_id: Number(selectedCampaign),
            base_message: message,
            segments: [variant.segment],
            language: variant.language || "English",
          },
          { timeout: 120000 },
        ),
      "Segment variant regenerated",
    );
    const replacement = response?.data.variants?.[0];
    if (replacement) {
      setVariants((items) =>
        items.map((item) =>
          item.id === variant.id || item.segment === variant.segment
            ? replacement
            : item,
        ),
      );
    }
  }

  function insertPlaceholder(placeholder) {
    const editor = messageEditorRef.current;
    const start = editor?.selectionStart ?? message.length;
    const end = editor?.selectionEnd ?? message.length;
    const updated = `${message.slice(0, start)}${placeholder}${message.slice(end)}`;
    updateEditorMessage(updated);
    requestAnimationFrame(() => {
      if (!editor) return;
      editor.focus();
      editor.setSelectionRange(start + placeholder.length, start + placeholder.length);
    });
  }

  function highlightExcerpt(excerpt) {
    if (!excerpt || !messageEditorRef.current) return;
    const editor = messageEditorRef.current;
    const index = message.indexOf(excerpt);
    if (index < 0) return;
    editor.focus();
    editor.setSelectionRange(index, index + excerpt.length);
  }

  async function saveVariant(variant) {
    const response = await runAction(
      `variant-${variant.id}`,
      () => api.put(`/ai/variants/${variant.id}`, { text: variant.text }),
      "Variant saved",
    );
    if (response) notify("Variant saved");
  }

  function chooseRecipient(value) {
    setSelectedRecipient(value);
    const member = audienceMembers.find((item) => String(item.id) === value);
    if (member) {
      setRecipient({
        name: member.name || "",
        city: member.city || "",
        age: member.age || "",
        occupation: member.occupation || "",
        language: member.preferred_language || "English",
        role: member.organization_department || "",
      });
    }
  }

  async function previewRecipient() {
    const response = await runAction(
      "preview",
      () =>
        api.post(
          "/ai/personalize/preview",
          {
            variant_id: null,
            base_message: message,
            recipient: {
              ...recipient,
              age: recipient.age ? Number(recipient.age) : null,
            },
            channel: form.channel,
          },
          { timeout: 120000 },
        ),
      "Recipient preview updated",
    );
    if (response) setPreview(response.data.message);
  }

  async function analyzeTone() {
    if (!message.trim()) {
      setError("Write or generate a message before analyzing its tone.");
      return;
    }
    const response = await runAction(
      "tone",
      () =>
        api.post(
          "/ai/analyze-tone",
          {
            text: message,
            campaign_type: form.campaign_type,
            channel: form.channel,
            content_id: contentId,
          },
          { timeout: 120000 },
        ),
      "Tone analysis complete",
    );
    if (response) setToneResult(response.data);
    if (response) setToneIsStale(false);
  }

  async function improveTone(targetTone, instruction) {
    const response = await runAction(
      "improve-tone",
      () =>
        api.post(
          "/ai/improve-tone",
          {
            text: message,
            campaign_type: form.campaign_type,
            channel: form.channel,
            content_id: contentId,
            target_tone: targetTone,
            instruction,
          },
          { timeout: 120000 },
        ),
      "Improved version ready",
    );
    if (response) setImprovedText(response.data.improved);
  }

  async function applyToneSuggestion(suggestion) {
    await improveTone("suggestion", suggestion);
  }

  async function runReview() {
    if (!message.trim()) {
      setError("Write or generate a message before reviewing it.");
      return;
    }
    const response = await runAction(
      "review",
      () =>
        api.post(
          "/ai/review",
          {
            text: message,
            channel: form.channel,
            campaign_id: selectedCampaign ? Number(selectedCampaign) : null,
            content_id: contentId,
          },
          { timeout: 120000 },
        ),
      "AI review complete",
    );
    if (response) {
      setContentId(response.data.content_id);
      setReviewResult(response.data);
      setReviewIsStale(false);
      setSelectedFixes([]);
      setAppliedFixes([]);
    }
  }

  async function saveCampaignContent(item) {
    const response = await runAction(
      `save-campaign-content-${item.id}`,
      () => api.put(`/ai/campaign-content/${item.id}`, { message: item.text }),
      "Campaign content saved",
    );
    if (response) {
      setCampaignContentItems((items) =>
        items.map((current) =>
          current.id === item.id
            ? { ...current, text: response.data.text, status: response.data.status, review_stale: Boolean(current.review) }
            : current,
        ),
      );
      if (item.language === "English" && item.segment === "All") {
        setMessage(response.data.text);
        setContentStatus("Draft");
        setReviewIsStale(Boolean(reviewResult));
      }
    }
  }

  async function reviewCampaignContent(item) {
    const response = await runAction(
      `review-campaign-content-${item.id}`,
      () =>
        api.post(
          "/ai/review",
          {
            text: item.text,
            channel: item.channel,
            campaign_id: Number(selectedCampaign),
            content_id: item.generated_content_id,
            campaign_content_id: item.id,
          },
          { timeout: 120000 },
        ),
      "Campaign content reviewed",
    );
    if (response) {
      setCampaignContentItems((items) =>
        items.map((current) =>
          current.id === item.id
            ? { ...current, review: response.data, review_stale: false }
            : current,
        ),
      );
    }
  }

  function toggleCampaignFix(itemId, index, checked) {
    setSelectedCampaignFixes((current) => {
      const selected = current[itemId] || [];
      return {
        ...current,
        [itemId]: checked
          ? [...new Set([...selected, index])]
          : selected.filter((item) => item !== index),
      };
    });
  }

  async function createCampaignContentRevision(item) {
    const response = await runAction(
      `campaign-content-revision-${item.id}`,
      () => api.post(`/ai/campaign-content/${item.id}/revision`),
      "A draft revision was created; the approved message remains unchanged.",
    );
    if (!response) return;

    const revision = {
      ...item,
      ...response.data,
      review_stale: true,
    };
    setCampaignContentItems((items) => [...items, revision]);
    setExpandedApprovalContentIds((ids) => [...ids, revision.id]);
    if (item.language === "English" && item.segment === "All") {
      setContentId(revision.generated_content_id);
      setContentStatus("Draft");
      setMessage(revision.text);
      setReviewResult(null);
      setReviewIsStale(false);
      await refreshHistory();
    }
  }

  async function fixCampaignContent(item, indices) {
    const fixableIssues = (item.review?.issues || [])
      .map((issue, index) => ({ issue, index }))
      .filter(({ issue, index }) =>
        indices.includes(index) &&
        (issue.suggested_fix || issue.critical || issue.excerpt),
      );
    if (!fixableIssues.length) {
      setError("Select at least one review issue with a suggested fix.");
      return;
    }

    const response = await runAction(
      `fix-campaign-content-${item.id}`,
      async () => {
        const fixed = await api.post("/ai/review/fix", {
          text: item.text,
          channel: item.channel,
          issues: fixableIssues.map(({ issue }) =>
            `${issue.message}${issue.suggested_fix ? ` Suggested correction: ${issue.suggested_fix}` : ""}`,
          ),
        }, { timeout: 120000 });

        let target = item;
        if (item.status === "Approved") {
          const revisionResponse = await api.post(
            `/ai/campaign-content/${item.id}/revision`,
          );
          target = {
            ...item,
            ...revisionResponse.data,
            review_stale: true,
          };
          setCampaignContentItems((items) => [...items, target]);
          setExpandedApprovalContentIds((ids) => [...ids, target.id]);
        }

        const saved = await api.put(`/ai/campaign-content/${target.id}`, {
          message: fixed.data.message,
        });
        return { target, saved: saved.data, message: fixed.data.message };
      },
      item.status === "Approved"
        ? "A draft revision was created with the fixes; the approved message is unchanged."
        : "Fixes applied to the campaign message. Review the updated copy before submitting.",
    );
    if (!response) return;

    setCampaignContentItems((items) =>
      items.map((current) =>
        current.id === response.target.id
          ? {
              ...current,
              text: response.saved.text,
              status: response.saved.status,
              review_stale: Boolean(current.review),
            }
          : current,
      ),
    );
    setSelectedCampaignFixes((current) => ({
      ...current,
      [item.id]: (current[item.id] || []).filter(
        (index) => !indices.includes(index),
      ),
    }));

    if (item.language === "English" && item.segment === "All") {
      setContentId(response.target.generated_content_id);
      setContentStatus("Draft");
      setMessage(response.message);
      setReviewIsStale(Boolean(reviewResult));
      setReviewResult(null);
      setHistory((historyItems) =>
        historyItems.map((historyItem) =>
          historyItem.id === response.target.generated_content_id
            ? {
                ...historyItem,
                message: response.message,
                status: "Draft",
              }
            : historyItem,
        ),
      );
      if (response.target.id !== item.id) await refreshHistory();
    }
  }

  async function changeCampaignContentStatus(item, action) {
    const response = await runAction(
      `${action}-campaign-content-${item.id}`,
      () =>
        api.post(`/ai/campaign-content/${item.id}/${action}`, {
          comment: approvalComment || null,
        }),
      action === "approve" ? "Campaign message approved" : "Submitted for approval",
    );
    if (response) {
      setCampaignContentItems((items) =>
        items.map((current) =>
          current.id === item.id
            ? { ...current, status: response.data.status }
            : current,
        ),
      );
    }
  }

  async function saveDraft() {
    if (!contentId) {
      setError("Generate a message before saving it as a draft.");
      return;
    }
    const response = await runAction(
      "draft",
      () => api.put(`/ai/content/${contentId}`, { message }),
      "Draft saved",
    );
    if (response) {
      setContentStatus(response.data.status);
      setHistory((items) =>
        items.map((item) =>
          item.id === contentId ? { ...item, message, status: response.data.status } : item,
        ),
      );
    }
  }

  async function saveTemplate() {
    if (!contentId) {
      setError("Generate a message before saving it as a template.");
      return;
    }
    if (!templateName.trim()) {
      setError("Enter a name for this template.");
      return;
    }
    await runAction(
      "template",
      () =>
        api.post(`/ai/content/${contentId}/save-template`, {
          name: templateName.trim(),
        }),
      "Template saved",
    );
  }

  async function updateContentForReview(nextMessage, fixedIndices = []) {
    let targetContentId = contentId;
    const editingApprovedContent = activeContentStatus === "Approved";
    if (editingApprovedContent && contentId) {
      const revision = await runAction(
        `revision-${contentId}`,
        () => api.post(`/ai/content/${contentId}/revision`),
        "A draft revision was created; the approved message remains unchanged.",
      );
      if (!revision) return;
      targetContentId = revision.data.id;
      setContentId(targetContentId);
      setCampaignContentItems([]);
    }

    if (targetContentId) {
      const response = await runAction(
        "autofix",
        () => api.put(`/ai/content/${targetContentId}`, { message: nextMessage }),
        fixedIndices.length
          ? `${fixedIndices.length} suggested fix${fixedIndices.length === 1 ? "" : "es"} applied`
          : "Suggested fix applied",
      );
      if (!response) return;
    }
    setMessage(nextMessage);
    setContentStatus("Draft");
    if (targetContentId) {
      if (editingApprovedContent) {
        await refreshHistory();
      } else {
        setHistory((items) =>
          items.map((item) =>
            item.id === targetContentId
              ? { ...item, message: nextMessage, status: "Draft" }
              : item,
          ),
        );
      }
    }
    setReviewIsStale(Boolean(reviewResult));
    setAppliedFixes((current) => [...new Set([...current, ...fixedIndices])]);
    setSelectedFixes((current) =>
      current.filter((index) => !fixedIndices.includes(index)),
    );
  }

  function toggleReviewFix(index, checked) {
    setSelectedFixes((current) =>
      checked
        ? [...new Set([...current, index])]
        : current.filter((item) => item !== index),
    );
  }

  function toggleAllReviewFixes(checked) {
    setSelectedFixes(
      checked ? availableFixes.map(({ index }) => index) : [],
    );
  }

  async function applyReviewFixes(indices) {
    const issuesToFix = availableFixes
      .filter(({ index }) => indices.includes(index) && !appliedFixes.includes(index))
    if (!issuesToFix.length) {
      setError("Select at least one available suggested fix.");
      return;
    }
    const response = await runAction(
      "autofix",
      () =>
        api.post("/ai/review/fix", {
          text: message,
          channel: form.channel,
          issues: issuesToFix.map(({ issue }) =>
            `${issue.message}${issue.suggested_fix ? ` Suggested correction: ${issue.suggested_fix}` : ""}`,
          ),
        }, { timeout: 120000 }),
    );
    if (!response) return;
    await updateContentForReview(
      response.data.message,
      issuesToFix.map(({ index }) => index),
    );
  }

  async function archiveHistoryItem(item) {
    const response = await runAction(
      `archive-${item.id}`,
      () => api.delete(`/ai/history/${item.id}`),
      "Generation removed from history",
    );
    if (response) {
      setHistory((items) => items.filter((entry) => entry.id !== item.id));
    }
  }

  async function saveHistoryTitle(item) {
    const title = historyTitle.trim();
    if (title.length < 3) {
      setError("The history title must be at least 3 characters.");
      return;
    }
    const response = await runAction(
      `edit-history-title-${item.id}`,
      () => api.patch(`/ai/history/${item.id}`, { title }),
      "History title updated",
    );
    if (!response) return;
    setHistory((items) =>
      items.map((entry) =>
        entry.id === item.id
          ? { ...entry, title, topic: title }
          : entry,
      ),
    );
    setEditingHistoryId(null);
  }

  async function submitForReview() {
    if (!contentId) {
      setError("Generate content before submitting it for review.");
      return;
    }
    const response = await runAction(
      "submit",
      () => api.post(`/ai/content/${contentId}/submit`),
      "Submitted for review",
    );
    if (response) {
      setContentStatus(response.data.status);
      setHistory((items) =>
        items.map((item) =>
          item.id === contentId ? { ...item, status: response.data.status } : item,
        ),
      );
      setApprovalHistory((items) => [
        { action: "Submitted", created_at: new Date().toISOString() },
        ...items.filter((item) => item.action !== "Submitted"),
      ]);
    }
  }

  async function decideApproval(action) {
    if (!contentId) return;
    const response = await runAction(
      action,
      () =>
        api.post(`/ai/content/${contentId}/${action}`, {
          comment: approvalComment || null,
        }),
      action === "approve" ? "Content approved" : "Content rejected",
    );
    if (response) {
      setContentStatus(response.data.status);
      setHistory((items) =>
        items.map((item) =>
          item.id === contentId ? { ...item, status: response.data.status } : item,
        ),
      );
      setApprovalHistory((items) => [
        {
          action: action === "approve" ? "Approved" : "Rejected",
          comment: approvalComment,
          created_at: new Date().toISOString(),
        },
        ...items.filter(
          (item) => item.action !== (action === "approve" ? "Approved" : "Rejected"),
        ),
      ]);
    }
  }

  async function loadApprovalHistory(id = contentId, campaignContentId) {
    if (!id) return;
    const response = await runAction(
      "history",
      () =>
        api.get(`/ai/content/${id}/history`, {
          params: campaignContentId
            ? { campaign_content_id: campaignContentId }
            : undefined,
        }),
    );
    if (response) setApprovalHistory(response.data);
  }

  async function loadHistoryItem(item) {
    setContentId(item.id);
    setContentStatus(item.status);
    setSelectedCampaignFixes({});
    setMessage(item.message);
    setSelectedCampaign(item.campaign_id ? String(item.campaign_id) : "");
    if (!item.campaign_id) setCampaignContentItems([]);
    setForm((current) => ({
      ...current,
      campaign_type: campaignType(item.campaign_type),
      channel: item.channel,
      length: item.channel === "Email" ? "email long" : "SMS short",
      topic: item.topic || "",
    }));
    setReviewResult(null);
    setReviewIsStale(false);
    setToneResult(null);
    setToneIsStale(false);
    setImprovedText("");
    setSelectedFixes([]);
    setAppliedFixes([]);
    setStep(5);
    await loadApprovalHistory(item.id);
  }

  async function editHistoryItem(item) {
    if (item.status === "Approved") {
      const response = await runAction(
        `revision-${item.id}`,
        () => api.post(`/ai/content/${item.id}/revision`),
        "An editable Draft revision was created; the approved copy is unchanged",
      );
      if (!response) return;
      const revision = response.data;
      setContentId(revision.id);
      setContentStatus("Draft");
      setSelectedCampaignFixes({});
      setMessage(revision.message);
      setSelectedCampaign(revision.campaign_id ? String(revision.campaign_id) : "");
      setCampaignContentItems([]);
      setForm((current) => ({
        ...current,
        campaign_type: campaignType(revision.campaign_type),
        channel: revision.channel,
        length: revision.channel === "Email" ? "email long" : "SMS short",
        topic: revision.topic || "",
      }));
      setTranslations([]);
      setVariants([]);
      setToneResult(null);
      setReviewResult(null);
      setImprovedText("");
      setApprovalHistory([]);
      setReviewIsStale(false);
      setToneIsStale(false);
      setStep(0);
      await refreshHistory();
      return;
    }
    await loadHistoryItem(item);
    setStep(0);
  }

  async function copyMessage(text = message) {
    try {
      await navigator.clipboard.writeText(text);
      notify("Copied to clipboard");
    } catch {
      setError("Unable to access the clipboard. Copy the text manually.");
    }
  }

  async function regenerate() {
    await generateMessage();
  }

  async function rerunTranslation(translation) {
    const response = await runAction(
      `retranslate-${translation.id}`,
      () =>
        api.post(
          "/ai/translate",
          {
            text: message,
            target_language: translation.language,
            campaign_id: selectedCampaign ? Number(selectedCampaign) : null,
            force_refresh: true,
          },
          { timeout: 120000 },
        ),
      "Translation regenerated",
    );
    if (response) {
      setTranslations((items) =>
        items.map((item) =>
          item.id === translation.id
            ? {
                ...item,
                id: response.data.id,
                text: response.data.text,
                status: response.data.status,
              }
            : item,
        ),
      );
    }
  }

  const isManager = ["admin", "campaign manager"].includes(
    JSON.parse(localStorage.getItem("user") || "null")?.role?.toLowerCase(),
  );

  return (
    <main className="content-studio">
      <header className="studio-heading">
        <div>
          <span className="studio-eyebrow"><Sparkles size={15} /> AI</span>
          <h1>Content Studio</h1>
          <p>Generate, translate, personalize, review, and approve campaign content.</p>
        </div>
        <button
          className="studio-button studio-button-primary"
          type="button"
          onClick={runFullPipeline}
          disabled={Boolean(loadingAction)}
        >
          {loadingAction === "pipeline" ? <Loader2 className="studio-spin" size={17} /> : <Sparkles size={17} />}
          Run complete pipeline
        </button>
      </header>

      <div className="studio-toolbar">
        <label className="studio-field studio-campaign-field">
          Campaign
          <select
            value={selectedCampaign}
            onChange={(event) => handleCampaignChange(event.target.value)}
          >
            <option value="">Choose a campaign</option>
            {campaigns.map((campaign) => (
              <option key={campaign.id} value={campaign.id}>
                {campaign.title}
              </option>
            ))}
          </select>
        </label>
        <div className="studio-stepper" aria-label="Content workflow progress">
          {STEPS.map((title, index) => (
            <button
              key={title}
              type="button"
              className={`studio-step ${step === index ? "is-active" : ""} ${step > index ? "is-done" : ""}`}
              onClick={() => setStep(index)}
              aria-current={step === index ? "step" : undefined}
            >
              <span>{step > index ? <Check size={14} /> : index + 1}</span>
              {title}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="studio-alert" role="alert">
          <AlertTriangle size={18} />
          <span>{error}</span>
          <button type="button" onClick={() => setError("")} aria-label="Dismiss error">
            <X size={16} />
          </button>
        </div>
      )}

      <div className="studio-layout">
        <section className="studio-main-card">
          {step === 0 && (
            <>
              <div className="studio-section-heading">
                <div><span>Step 1</span><h2>Generate a campaign message</h2></div>
                <Sparkles size={22} />
              </div>
              <div className="studio-form-grid">
                <label className="studio-field studio-wide">
                  Topic
                  <input name="topic" value={form.topic} onChange={updateForm} placeholder="e.g. polio camp this Sunday" />
                </label>
                <label className="studio-field">
                  Campaign type
                  <select name="campaign_type" value={form.campaign_type} onChange={updateForm}>
                    <option value="awareness">Awareness</option>
                    <option value="emergency alert">Emergency alert</option>
                    <option value="education">Education</option>
                    <option value="announcement">Announcement</option>
                  </select>
                </label>
                <label className="studio-field">
                  Audience description
                  <input name="audience" value={form.audience} onChange={updateForm} />
                </label>
                <label className="studio-field">
                  Tone
                  <select name="tone" value={form.tone} onChange={updateForm}>
                    <option value="formal">Formal</option>
                    <option value="friendly">Friendly</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </label>
                <label className="studio-field">
                  Channel
                  <select name="channel" value={form.channel} onChange={updateForm}>
                    <option>SMS</option>
                    <option>WhatsApp</option>
                    <option>Email</option>
                    <option>Push</option>
                  </select>
                  <small className="channel-length-help">
                    {form.channel === "Email"
                      ? "Email uses a detailed format."
                      : form.channel === "SMS"
                        ? "SMS is concise and limited to 160 characters."
                        : `${form.channel} uses concise, easy-to-scan copy.`}
                  </small>
                </label>
                <label className="studio-field studio-wide">
                  Key points <small>One item per line</small>
                  <textarea name="key_points" value={form.key_points} onChange={updateForm} rows={3} placeholder={"Date and time\nVenue\nContact number"} />
                </label>
              </div>
              <div className="studio-actions">
                <button className="studio-button studio-button-primary" type="button" onClick={generateMessage} disabled={Boolean(loadingAction)}>
                  {loadingAction === "generate" ? <Loader2 className="studio-spin" size={17} /> : <Sparkles size={17} />}
                  Generate with AI
                </button>
                <button className="studio-button" type="button" onClick={runFullPipeline} disabled={Boolean(loadingAction) || !selectedCampaign}>
                  Run entire workflow
                </button>
              </div>
              {message && <Editor editorRef={messageEditorRef} message={message} setMessage={updateEditorMessage} limit={smsLimit} shortened={smsShortenedMessage === message} />}
              {message && (
                <div className="studio-actions studio-secondary-actions">
                  <button className="studio-button" type="button" onClick={regenerate} disabled={Boolean(loadingAction)}><RefreshCw size={16} /> Regenerate</button>
                  <button className="studio-button" type="button" onClick={() => copyMessage()}><Clipboard size={16} /> Copy</button>
                  <button className="studio-button" type="button" onClick={saveDraft} disabled={Boolean(loadingAction)}><Save size={16} /> Save as draft</button>
                  <input className="template-name" value={templateName} onChange={(event) => setTemplateName(event.target.value)} placeholder="Template name" aria-label="Template name" />
                  <button className="studio-button" type="button" onClick={saveTemplate} disabled={Boolean(loadingAction)}><FileText size={16} /> Save as template</button>
                </div>
              )}
            </>
          )}

          {step === 1 && (
            <>
              <div className="studio-section-heading">
                <div><span>Step 2</span><h2>Translate your message</h2></div><Languages size={22} />
              </div>
              <p className="studio-help">Choose one or more Indian languages. Placeholders, links, dates, and numbers are protected.</p>
              <div className="language-checklist">
                {LANGUAGES.map((language) => (
                  <label key={language} className="language-option">
                    <input type="checkbox" checked={selectedLanguages.includes(language)} onChange={() => toggleLanguage(language)} />
                    <span>{language}</span>
                  </label>
                ))}
              </div>
              <div className="studio-actions">
                <button className="studio-button studio-button-primary" type="button" onClick={() => translateAll(false)} disabled={Boolean(loadingAction)}>
                  {loadingAction === "translate" ? <Loader2 className="studio-spin" size={17} /> : <Languages size={17} />}
                  Translate all
                </button>
                {translations.length > 0 && <button className="studio-button" type="button" onClick={() => translateAll(true)} disabled={Boolean(loadingAction)}><RefreshCw size={16} /> Re-translate</button>}
              </div>
              <div className="translation-cards">
                <article className="translation-card source-card">
                  <div className="translation-card-title"><strong>English</strong><span>Source</span></div>
                  <p>{message || "Generate or enter a message first."}</p>
                  <MessagePreview
                    title="English source message"
                    subtitle={`${form.channel} · Campaign source`}
                    text={message}
                  />
                </article>
                {translations.map((translation, index) => (
                  <article className="translation-card" key={`${translation.id || translation.language}-${index}`}>
                    <div className="translation-card-title">
                      <strong>{translation.language}</strong>
                      <span className={`status-badge status-${translation.status?.toLowerCase().replaceAll("-", "")}`}>{translation.status || "Auto-translated"}</span>
                    </div>
                    <textarea className="indic-text" lang="und" rows={4} value={translation.text} onChange={(event) => setTranslations((items) => items.map((item, itemIndex) => itemIndex === index ? { ...item, text: event.target.value } : item))} />
                    <MessagePreview
                      title={`${translation.language} translation`}
                      subtitle={`${form.channel} · ${translation.status || "Auto-translated"}`}
                      text={translation.text}
                      language={translation.language}
                    />
                    <div className="translation-actions">
                      <button type="button" className="studio-button studio-button-small" onClick={() => saveTranslation(translation)} disabled={Boolean(loadingAction)}><Check size={14} /> Mark reviewed</button>
                      {translation.status === "Reviewed" && <button type="button" className="studio-button studio-button-small" onClick={() => markTranslationApproved(translation)} disabled={Boolean(loadingAction)}>Approve</button>}
                      <button type="button" className="studio-button studio-button-small" onClick={() => rerunTranslation(translation)} disabled={Boolean(loadingAction)}><RefreshCw size={14} /> Re-translate</button>
                    </div>
                  </article>
                ))}
              </div>
            </>
          )}

          {step === 2 && (
            <>
              <div className="studio-section-heading"><div><span>Step 3</span><h2>Personalize by audience segment</h2></div><Sparkles size={22} /></div>
              <p className="studio-help">Variants are generated from the audience segments selected for this campaign.</p>
              {campaignSegments.length > 0 ? (
                <div className="campaign-segment-list">
                  {campaignSegments.map((segment) => (
                    <div className="campaign-segment-option" key={segment.id}>
                      <span className="campaign-segment-details">
                        <strong>{segment.name}</strong>
                        <span>{segment.description || "Audience group"}</span>
                      </span>
                      <span className="campaign-segment-check">Selected</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="studio-help">This campaign has no saved audience segments. Add them in Campaign Management to enable segment variants.</p>
              )}
              <div className="placeholder-helper">
                <strong>Insert a placeholder</strong>
                {["[Name]", "[City]", "{age}", "{occupation}", "{role}"].map((placeholder) => (
                  <button className="placeholder-chip" key={placeholder} type="button" onClick={() => insertPlaceholder(placeholder)}>{placeholder}</button>
                ))}
              </div>
              <p className="placeholder-note">Every AI draft includes [Name] and [City]. Add real recipient details in the preview to personalize them.</p>
              <Editor editorRef={messageEditorRef} message={message} setMessage={updateEditorMessage} limit={smsLimit} shortened={smsShortenedMessage === message} />
              <div className="studio-actions">
                <button className="studio-button studio-button-primary" type="button" onClick={generateVariants} disabled={Boolean(loadingAction)}>
                  {loadingAction === "variants" ? <Loader2 className="studio-spin" size={17} /> : <Sparkles size={17} />} Generate variants
                </button>
              </div>
              <div className="variant-grid">
                {variants.map((variant, index) => (
                  <article className="variant-card" key={variant.id || `${variant.segment}-${index}`}>
                    <header><strong>{variant.segment}</strong><span>{variant.language || "English"}</span></header>
                    <textarea value={variant.text} rows={5} onChange={(event) => setVariants((items) => items.map((item, itemIndex) => itemIndex === index ? { ...item, text: event.target.value } : item))} />
                    <MessagePreview
                      title={`${variant.segment} message`}
                      subtitle={`${variant.language || "English"} · Audience version`}
                      text={variant.text}
                      language={variant.language || "English"}
                    />
                    {variant.id && <button className="studio-button studio-button-small" type="button" onClick={() => saveVariant(variant)} disabled={Boolean(loadingAction)}><Save size={14} /> Save edit</button>}
                    <button className="studio-button studio-button-small" type="button" onClick={() => regenerateVariant(variant)} disabled={Boolean(loadingAction)}><RefreshCw size={14} /> Regenerate</button>
                  </article>
                ))}
              </div>
              <div className="recipient-preview">
                <h3>Preview as recipient</h3>
                <label className="studio-field">Sample audience member
                  <select value={selectedRecipient} onChange={(event) => chooseRecipient(event.target.value)}>
                    <option value="">Enter sample details manually</option>
                    {audienceMembers.map((member) => <option key={member.id} value={member.id}>{member.name} · {member.city || "Unknown city"}</option>)}
                  </select>
                </label>
                <div className="recipient-fields">
                  {["name", "age", "occupation", "city", "role"].map((field) => (
                    <label className="studio-field" key={field}>{field[0].toUpperCase() + field.slice(1)}
                      <input value={recipient[field]} onChange={(event) => setRecipient((current) => ({ ...current, [field]: event.target.value }))} />
                    </label>
                  ))}
                  <label className="studio-field">Language
                    <select value={recipient.language} onChange={(event) => setRecipient((current) => ({ ...current, language: event.target.value }))}>
                      <option>English</option>{LANGUAGES.map((language) => <option key={language}>{language}</option>)}
                    </select>
                  </label>
                </div>
                <button className="studio-button" type="button" onClick={previewRecipient} disabled={Boolean(loadingAction)}>Preview message</button>
                {preview && (
                  <div className="recipient-preview-result-wrap">
                    <p className="recipient-preview-result indic-text" lang="und">{preview}</p>
                    <MessagePreview
                      title="Personalized recipient preview"
                      subtitle={`${recipient.language} · Sample audience member`}
                      text={preview}
                      language={recipient.language}
                    />
                  </div>
                )}
              </div>
            </>
          )}

          {step === 3 && (
            <>
              <div className="studio-section-heading"><div><span>Step 4</span><h2>Tone and clarity</h2></div><Sparkles size={22} /></div>
              <div className="tone-actions">
                <button className="studio-button studio-button-primary" type="button" onClick={analyzeTone} disabled={Boolean(loadingAction)}>{loadingAction === "tone" ? <Loader2 className="studio-spin" size={16} /> : <ShieldCheck size={16} />} Analyze tone</button>
                {[
                  ["formal", "Make it more formal"],
                  ["friendly", "Make it friendlier"],
                  ["shorter", "Make it shorter"],
                  ["urgent", "Make it more urgent"],
                ].map(([tone, label]) => <button className="studio-button studio-button-small" key={tone} type="button" onClick={() => improveTone(tone)} disabled={Boolean(loadingAction)}>{label}</button>)}
              </div>
              {toneResult && (
                <div className="tone-report">
                  <div className="tone-score"><span>Clarity</span><strong>{Math.round(toneResult.clarity_score)}<small>/100</small></strong></div>
                  <div className="tone-score"><span>Sentiment</span><strong>{Number(toneResult.sentiment_score).toFixed(2)}</strong></div>
                  <div className="tone-score"><span>Readability</span><strong>{toneResult.readability_level}</strong></div>
                  <div className="tone-score"><span>Detected tone</span><strong>{toneResult.detected_tone}</strong></div>
                  {toneIsStale && <p className="review-stale" role="status">The message changed after this tone analysis. Its results are still here; analyze again to refresh them.</p>}
                  <p className="tone-expected">Expected: {toneResult.expected_tone}</p>
                  {toneResult.suggestions?.length > 0 && <ul className="tone-suggestions">{toneResult.suggestions.map((suggestion, index) => <li key={`${suggestion}-${index}`}><span>{suggestion}</span><button className="studio-button studio-button-small" type="button" onClick={() => applyToneSuggestion(suggestion)} disabled={Boolean(loadingAction)}>Apply suggestion</button></li>)}</ul>}
                </div>
              )}
              {improvedText && (
                <div className="before-after">
                  <div>
                    <strong>Before</strong><p>{message}</p>
                    <MessagePreview title="Original message" text={message} />
                  </div>
                  <div>
                    <strong>Improved</strong><p>{improvedText}</p>
                    <MessagePreview title="Improved message" text={improvedText} language="English" />
                  </div>
                  <button className="studio-button studio-button-primary" type="button" onClick={() => updateContentForReview(improvedText)}>Use improved version</button>
                </div>
              )}
            </>
          )}

          {step === 4 && (
            <>
              <div className="studio-section-heading"><div><span>Step 5</span><h2>AI quality and compliance review</h2></div><ShieldCheck size={22} /></div>
              <Editor editorRef={messageEditorRef} message={message} setMessage={updateEditorMessage} limit={smsLimit} shortened={smsShortenedMessage === message} />
              <div className="studio-actions"><button className="studio-button studio-button-primary" type="button" onClick={runReview} disabled={Boolean(loadingAction)}>{loadingAction === "review" ? <Loader2 className="studio-spin" size={17} /> : <ShieldCheck size={17} />} Run AI review</button></div>
              {reviewResult && <div className="review-report">
                <div className="review-score"><strong>{reviewResult.overall_score}</strong><span>Overall score</span></div>
                <div className="review-status">{reviewResult.can_approve ? "No critical issues" : "Critical issues must be fixed before approval"}</div>
                {reviewIsStale && <p className="review-stale" role="status">The message changed after this review. Your findings are still here; run the review again before submitting.</p>}
                {reviewResult.issues?.length ? (
                  <>
                    {availableFixes.length > 0 && (
                      <div className="review-fix-toolbar">
                        <label className="review-select-all">
                          <input
                            type="checkbox"
                            checked={
                              availableFixes.length > 0 &&
                              availableFixes.every(({ index }) =>
                                selectedFixes.includes(index),
                              )
                            }
                            onChange={(event) =>
                              toggleAllReviewFixes(event.target.checked)
                            }
                          />
                          Select all available fixes ({availableFixes.length})
                        </label>
                        <div className="studio-actions">
                          <button
                            className="studio-button studio-button-small"
                            type="button"
                            onClick={() =>
                              applyReviewFixes(
                                selectedAvailableFixes.map(({ index }) => index),
                              )
                            }
                            disabled={
                              !selectedAvailableFixes.length ||
                              Boolean(loadingAction)
                            }
                          >
                            Apply selected ({selectedAvailableFixes.length})
                          </button>
                          <button
                            className="studio-button studio-button-primary studio-button-small"
                            type="button"
                            onClick={() =>
                              applyReviewFixes(
                                availableFixes.map(({ index }) => index),
                              )
                            }
                            disabled={
                              !availableFixes.length || Boolean(loadingAction)
                            }
                          >
                            Fix all ({availableFixes.length})
                          </button>
                        </div>
                      </div>
                    )}
                    <ul className="review-issues">{reviewResult.issues.map((issue, index) => {
                      const canFix = Boolean(
                        issue.suggested_fix || issue.critical || issue.excerpt,
                      );
                      const wasFixed = appliedFixes.includes(index);
                      return (
                        <li key={`${issue.message}-${index}`} className={`issue-${issue.severity} ${wasFixed ? "issue-fixed" : ""}`}>
                          {canFix && !wasFixed && (
                            <label className="issue-select">
                              <input
                                type="checkbox"
                                checked={selectedFixes.includes(index)}
                                onChange={(event) =>
                                  toggleReviewFix(index, event.target.checked)
                                }
                                aria-label={`Select fix: ${issue.message}`}
                              />
                            </label>
                          )}
                          <div className="issue-details">
                            <strong>{issue.severity}{wasFixed ? " · fix applied" : ""}</strong>
                            <p>{issue.message}</p>
                            {issue.excerpt && <button type="button" className="issue-excerpt" onClick={() => highlightExcerpt(issue.excerpt)}>{issue.excerpt}</button>}
                            {issue.suggested_fix && <p className="issue-fix-preview"><strong>Suggested direction:</strong> {issue.suggested_fix}</p>}
                            {canFix && !wasFixed && (
                              <button
                                className="studio-button studio-button-small issue-fix-button"
                                type="button"
                                onClick={() => applyReviewFixes([index])}
                                disabled={Boolean(loadingAction)}
                              >
                                {loadingAction === "autofix"
                                  ? <Loader2 className="studio-spin" size={14} />
                                  : <Sparkles size={14} />}
                                Fix this
                              </button>
                            )}
                          </div>
                        </li>
                      );
                    })}</ul>
                  </>
                ) : <p className="empty-review">No issues found. Confirm details before approval.</p>}
                {reviewResult.suggestions?.length > 0 && <div className="review-suggestions"><strong>Suggestions</strong>{reviewResult.suggestions.map((suggestion, index) => <p key={`${suggestion}-${index}`}>{suggestion}</p>)}</div>}
              </div>}
              <div className="studio-actions">              <button className="studio-button" type="button" onClick={submitForReview} disabled={Boolean(loadingAction) || !contentId || !reviewResult || reviewIsStale}>Submit for approval</button></div>
            </>
          )}

          {step === 5 && (
            <>
              <div className="studio-section-heading"><div><span>Step 6</span><h2>Approval and campaign summary</h2></div><Check size={22} /></div>
              <div className="summary-status">
                <span className="summary-project">{selectedCampaignData?.title || "No campaign selected"}</span>
                <span className={`channel-badge channel-${form.channel.toLowerCase()}`}><MessageCircle size={14} />{form.channel}</span>
                <span className="summary-content-id">Content ID: {contentId || "Not generated"}</span>
                <span className={`status-badge status-${activeContentStatus.toLowerCase().replaceAll(" ", "")}`}>{activeContentStatus}</span>
              </div>
              {campaignContentItems.length === 0 && (message || translations.length > 0 || variants.length > 0) && (
                <div className="summary-grid">
                  <article className="summary-message-card summary-source-card">
                    <div className="summary-card-heading"><strong>English · {form.channel}</strong><span className={`status-badge status-${activeContentStatus.toLowerCase().replaceAll(" ", "")}`}>{activeContentStatus}</span></div>
                    <p>{message || "No content yet."}</p>
                    <MessagePreview title="English source message" subtitle={`${form.channel} · ${activeContentStatus}`} text={message} />
                  </article>
                  {translations.map((translation) => <article className="summary-message-card" key={translation.id}><div className="summary-card-heading"><strong>{translation.language}</strong><span className={`status-badge status-${translation.status?.toLowerCase().replaceAll("-", "")}`}>{translation.status}</span></div><p className="indic-text" lang="und">{translation.text}</p><MessagePreview title={`${translation.language} translation`} subtitle={`${form.channel} · ${translation.status || "Auto-translated"}`} text={translation.text} language={translation.language} /></article>)}
                  {variants.map((variant, index) => <article className="summary-message-card" key={variant.id || index}><div className="summary-card-heading"><strong>{variant.segment}</strong><span>{variant.language || "English"} · Audience version</span></div><p>{variant.text}</p><MessagePreview title={`${variant.segment} message`} subtitle={`${variant.language || "English"} · Audience version`} text={variant.text} language={variant.language || "English"} /></article>)}
                </div>
              )}
              {campaignContentItems.length > 0 && (
                <section className="approval-content-list">
                  <div className="approval-list-heading">
                    <div>
                      <h3>Campaign messages</h3>
                      <p>Open a message only when you need to edit or review it.</p>
                    </div>
                    <span className="approval-item-count">{campaignContentItems.length} items</span>
                  </div>
                  {campaignContentItems.map((item) => {
                    const isExpanded = expandedApprovalContentIds.includes(item.id);
                    return (
                      <article
                        className={`approval-content-card ${isExpanded ? "is-expanded" : ""}`}
                        key={item.id}
                      >
                        <button
                          className="approval-content-toggle"
                          type="button"
                          onClick={() => toggleApprovalContent(item.id)}
                          aria-expanded={isExpanded}
                        >
                          <span className="approval-content-title">
                            <strong>{item.language}</strong>
                            <span>{item.segment} · {item.channel}</span>
                          </span>
                          <span className="approval-toggle-meta">
                            <span className={`status-badge status-${item.status.toLowerCase().replaceAll(" ", "")}`}>{item.status}</span>
                            <span className="approval-content-action">{isExpanded ? "Close" : "Edit"}</span>
                            <ChevronDown className={isExpanded ? "is-rotated" : ""} size={17} />
                          </span>
                        </button>
                        {!isExpanded && (
                          <div className="approval-content-preview-wrap">
                            <p className="approval-content-preview">{item.text}</p>
                            <MessagePreview
                              title={`${item.language} · ${item.segment}`}
                              subtitle={`${item.channel} · ${item.status}`}
                              text={item.text}
                              language={item.language}
                            />
                          </div>
                        )}
                        {isExpanded && (
                          <div className="approval-content-editor">
                            <label className="studio-field">
                              Message text
                              <textarea
                                className="indic-text"
                                lang="und"
                                rows={5}
                                value={item.text}
                                readOnly={item.status === "Approved"}
                                onChange={(event) => setCampaignContentItems((items) => items.map((current) => current.id === item.id ? { ...current, text: event.target.value, review_stale: Boolean(current.review) } : current))}
                              />
                            </label>
                            {item.review && (
                              <div className={`approval-inline-review ${item.review.can_approve ? "review-passed" : "review-failed"}`}>
                                {item.review_stale && <strong>Content changed since this review. Run the review again before submitting.</strong>}
                                Score {item.review.overall_score}/100 · {item.review.issues?.length || 0} issue(s)
                                {item.status === "Approved" && item.review.issues?.length > 0 && (
                                  <p>The approved copy stays unchanged. Fixing it creates a separate draft revision.</p>
                                )}
                                {item.review.issues?.map((issue, index) => {
                                  const canFix = Boolean(issue.suggested_fix || issue.critical || issue.excerpt);
                                  return (
                                    <label className="campaign-review-issue" key={`${issue.message}-${index}`}>
                                      {canFix && (
                                        <input
                                          type="checkbox"
                                          checked={(selectedCampaignFixes[item.id] || []).includes(index)}
                                          onChange={(event) => toggleCampaignFix(item.id, index, event.target.checked)}
                                          aria-label={`Select fix: ${issue.message}`}
                                        />
                                      )}
                                      <span><strong>{issue.severity}:</strong> {issue.message}{issue.suggested_fix && <small>Suggested correction: {issue.suggested_fix}</small>}</span>
                                    </label>
                                  );
                                })}
                                {item.review.issues?.some((issue) => issue.suggested_fix || issue.critical || issue.excerpt) && (
                                  <div className="campaign-fix-actions">
                                    <button
                                      className="studio-button studio-button-small"
                                      type="button"
                                      onClick={() => fixCampaignContent(item, selectedCampaignFixes[item.id] || [])}
                                      disabled={Boolean(loadingAction) || !(selectedCampaignFixes[item.id] || []).length}
                                    >
                                      Fix selected ({selectedCampaignFixes[item.id]?.length || 0})
                                    </button>
                                    <button
                                      className="studio-button studio-button-small studio-button-primary"
                                      type="button"
                                      onClick={() => fixCampaignContent(item, item.review.issues.map((_, issueIndex) => issueIndex))}
                                      disabled={Boolean(loadingAction)}
                                    >
                                      Fix all
                                    </button>
                                  </div>
                                )}
                              </div>
                            )}
                            <div className="translation-actions">
                              {item.status === "Approved" && <button className="studio-button studio-button-small" type="button" onClick={() => createCampaignContentRevision(item)} disabled={Boolean(loadingAction)}><Pencil size={14} /> Create draft revision</button>}
                              {item.status !== "Approved" && <button className="studio-button studio-button-small" type="button" onClick={() => saveCampaignContent(item)} disabled={Boolean(loadingAction)}><Save size={14} /> Save edit</button>}
                              <button className="studio-button studio-button-small" type="button" onClick={() => reviewCampaignContent(item)} disabled={Boolean(loadingAction)}><ShieldCheck size={14} /> Run review</button>
                              {item.status !== "In Review" && item.status !== "Approved" && <button className="studio-button studio-button-small" type="button" onClick={() => changeCampaignContentStatus(item, "submit")} disabled={Boolean(loadingAction) || !item.review || !item.review.can_approve || item.review_stale}>Submit</button>}
                              {isManager && item.status === "In Review" && <button className="studio-button studio-button-small studio-button-primary" type="button" onClick={() => changeCampaignContentStatus(item, "approve")} disabled={Boolean(loadingAction) || !item.review?.can_approve || item.review_stale}>Approve</button>}
                              {isManager && item.status === "In Review" && <button className="studio-button studio-button-danger studio-button-small" type="button" onClick={() => changeCampaignContentStatus(item, "reject")} disabled={Boolean(loadingAction)}>Reject</button>}
                              {item.status === "Approved" && <span className="approval-item-final-status">Approved</span>}
                              {item.status === "In Review" && <span className="approval-item-final-status">Waiting for manager decision</span>}
                              <button className="studio-button studio-button-small" type="button" onClick={() => loadApprovalHistory(item.generated_content_id, item.id)} disabled={Boolean(loadingAction)}>History</button>
                            </div>
                          </div>
                        )}
                      </article>
                    );
                  })}
                </section>
              )}
              <section className="approval-decision-panel">
                <div className="approval-list-heading">
                  <div><h3>Campaign-level decision</h3><p>Submit or decide on the primary English message.</p></div>
                </div>
                <section className="approval-primary-review" aria-label="Primary message review">
                  <div className="approval-primary-review-heading">
                    <div>
                      <strong>Primary message review</strong>
                      {reviewResult && <span>Score {reviewResult.overall_score}/100 · {reviewResult.issues?.length || 0} issue(s)</span>}
                    </div>
                    <button className="studio-button studio-button-small" type="button" onClick={runReview} disabled={Boolean(loadingAction) || !message.trim()}>
                      {loadingAction === "review" ? <Loader2 className="studio-spin" size={14} /> : <ShieldCheck size={14} />}
                      Run AI review
                    </button>
                  </div>
                  {!reviewResult && <p className="approval-guidance">Run an AI review to check the primary message before submitting it.</p>}
                  {reviewResult && reviewIsStale && <p className="approval-guidance review-guidance-warning">The message changed after its last review. Run AI review again before submitting.</p>}
                  {reviewResult && !reviewResult.can_approve && !reviewIsStale && <p className="approval-guidance review-guidance-warning">Critical issues must be fixed and reviewed again before this message can be submitted or approved.</p>}
                  {reviewResult?.issues?.length > 0 && (
                    <>
                      <div className="approval-primary-issues">
                        {reviewResult.issues.map((issue, index) => {
                          const canFix = Boolean(issue.suggested_fix || issue.critical || issue.excerpt);
                          return (
                            <label className="campaign-review-issue" key={`${issue.message}-${index}`}>
                              {canFix && !appliedFixes.includes(index) && (
                                <input
                                  type="checkbox"
                                  checked={selectedFixes.includes(index)}
                                  onChange={(event) => toggleReviewFix(index, event.target.checked)}
                                  aria-label={`Select fix: ${issue.message}`}
                                />
                              )}
                              <span><strong>{issue.severity}{appliedFixes.includes(index) ? " · fix applied" : ""}:</strong> {issue.message}{issue.suggested_fix && <small>Suggested correction: {issue.suggested_fix}</small>}</span>
                            </label>
                          );
                        })}
                      </div>
                      {availableFixes.length > 0 && (
                        <div className="campaign-fix-actions">
                          <button
                            className="studio-button studio-button-small"
                            type="button"
                            onClick={() => applyReviewFixes(selectedAvailableFixes.map(({ index }) => index))}
                            disabled={!selectedAvailableFixes.length || Boolean(loadingAction)}
                          >
                            Fix selected ({selectedAvailableFixes.length})
                          </button>
                          <button
                            className="studio-button studio-button-small studio-button-primary"
                            type="button"
                            onClick={() => applyReviewFixes(availableFixes.map(({ index }) => index))}
                            disabled={Boolean(loadingAction)}
                          >
                            Fix all ({availableFixes.length})
                          </button>
                        </div>
                      )}
                    </>
                  )}
                  {reviewResult && !reviewResult.issues?.length && <p className="approval-guidance">No review issues found. Confirm the message details before submitting.</p>}
                </section>
                <label className="studio-field approval-comment">Manager comment<textarea value={approvalComment} onChange={(event) => setApprovalComment(event.target.value)} rows={2} placeholder="Add a note to the approval history" /></label>
                {(() => {
                  const status = activeContentStatus;
                  const reviewIsCurrent = Boolean(reviewResult) && !reviewIsStale;
                  const canSubmit = Boolean(contentId) && reviewIsCurrent && reviewResult.can_approve && !["In Review", "Approved"].includes(status);
                  const canDecide = reviewIsCurrent && reviewResult.can_approve && status === "In Review";
                  const guidance = !contentId
                    ? "Generate a message before starting approval."
                    : status === "Approved"
                      ? "This primary message is already approved."
                      : status === "In Review"
                        ? "This message is awaiting a manager decision."
                        : !reviewResult
                          ? "Run AI review to enable submission."
                          : reviewIsStale
                            ? "Run AI review again because the message has changed."
                            : !reviewResult.can_approve
                              ? "Fix critical issues and run AI review again to enable submission."
                              : "Submit for review first; manager approval becomes available after submission.";
                  return (
                    <>
                      <p className="approval-guidance">{guidance}</p>
                      <div className="studio-actions">
                        <button className="studio-button" type="button" onClick={submitForReview} disabled={Boolean(loadingAction) || !canSubmit}>Submit for review</button>
                        {isManager && <>
                          <button className="studio-button studio-button-primary" type="button" onClick={() => decideApproval("approve")} disabled={Boolean(loadingAction) || !canDecide}>Approve</button>
                          <button className="studio-button studio-button-danger" type="button" onClick={() => decideApproval("reject")} disabled={Boolean(loadingAction) || status !== "In Review"}>Reject</button>
                        </>}
                        <button className="studio-button" type="button" onClick={() => loadApprovalHistory()} disabled={Boolean(loadingAction) || !contentId}>View history</button>
                      </div>
                    </>
                  );
                })()}
              </section>
              {compactApprovalHistory.length > 0 && <ol className="approval-history">{compactApprovalHistory.map((item, index) => <li key={`${item.action}-${item.created_at}-${index}`}><strong>{item.action}{item.count > 1 ? ` · ${item.count} repeated entries` : ""}</strong>{item.comment && <span>{item.comment}</span>}<time>{new Date(item.created_at).toLocaleString()}</time></li>)}</ol>}
            </>
          )}

          <footer className="studio-navigation">
            <button className="studio-button" type="button" onClick={() => setStep((current) => Math.max(0, current - 1))} disabled={step === 0}><ArrowLeft size={16} /> Back</button>
            <span>{step + 1} of {STEPS.length}</span>
            <button className="studio-button" type="button" onClick={() => setStep((current) => Math.min(STEPS.length - 1, current + 1))} disabled={step === STEPS.length - 1}>Next <ArrowRight size={16} /></button>
          </footer>
        </section>

      </div>
      <section className="studio-history">
        <div className="history-heading"><div><span className="studio-eyebrow">One latest draft per title</span><h2>Recent generations</h2><p>Open a message to continue editing. Titles stay grouped by campaign.</p></div><span>{history.length}</span></div>
        {history.length === 0 && <p className="history-empty">Your recent generated messages will appear here.</p>}
        <div className="history-grid">
          {history.map((item) => (
            <article key={item.id} className={`history-item channel-${item.channel?.toLowerCase() || "sms"} ${contentId === item.id ? "is-selected" : ""}`}>
              <div className="history-item-topline">
                <span className={`channel-badge channel-${item.channel?.toLowerCase() || "sms"}`}><MessageCircle size={14} />{item.channel}</span>
                <span className={`status-badge status-${item.status?.toLowerCase().replaceAll(" ", "") || "draft"}`}>{item.status || "Draft"}</span>
              </div>
              {editingHistoryId === item.id ? (
                <label className="history-title-edit">History title
                  <input value={historyTitle} onChange={(event) => setHistoryTitle(event.target.value)} maxLength={500} autoFocus />
                </label>
              ) : (
                <button type="button" className="history-item-open" onClick={() => loadHistoryItem(item)}>
                  <strong>{item.title || item.topic || "Campaign message"}</strong>
                  <span className="history-campaign">{item.campaign_title || "General history · No campaign"}</span>
                  <span className="history-message-preview">{item.message}</span>
                  <small>{new Date(item.created_at).toLocaleString()}</small>
                </button>
              )}
              <div className="history-item-actions">
                {editingHistoryId !== item.id && (
                  <MessagePreview
                    title={item.title || item.topic || "Campaign message"}
                    subtitle={`${item.channel || "Message"} · ${item.campaign_title || "General history"}`}
                    text={item.message}
                  />
                )}
                {editingHistoryId === item.id ? (
                  <>
                    <button className="studio-button studio-button-primary studio-button-small" type="button" onClick={() => saveHistoryTitle(item)} disabled={Boolean(loadingAction)}><Save size={14} /> Save title</button>
                    <button className="studio-button studio-button-small" type="button" onClick={() => setEditingHistoryId(null)}>Cancel</button>
                  </>
                ) : (
                  <>
                    <button className="studio-button studio-button-small" type="button" onClick={() => editHistoryItem(item)} disabled={Boolean(loadingAction)} title={item.status === "Approved" ? "Create a Draft revision and preserve approved content" : "Edit this message"}><Pencil size={14} /> {item.status === "Approved" ? "Edit as draft" : "Edit message"}</button>
                    <button className="studio-button studio-button-small" type="button" onClick={() => { setEditingHistoryId(item.id); setHistoryTitle(item.title || item.topic || ""); }} disabled={Boolean(loadingAction)} title="Edit history title"><Pencil size={14} /> Edit title</button>
                    <button className="studio-button studio-button-danger studio-button-small" type="button" onClick={() => archiveHistoryItem(item)} disabled={Boolean(loadingAction)} aria-label={`Remove ${item.topic || "generated message"} from history`} title="Remove from history"><Trash2 size={14} /> Remove</button>
                  </>
                )}
              </div>
            </article>
          ))}
        </div>
      </section>
      {toast && <div className="studio-toast" role="status"><Check size={16} /> {toast}</div>}
    </main>
  );
}

function Editor({ message, setMessage, limit, editorRef, shortened }) {
  return (
    <div className="editor-wrap">
      <div className="editor-heading"><strong>Editable message</strong><span className={limit && message.length > limit ? "counter-over" : ""}>{message.length}{limit ? ` / ${limit}` : " characters"}</span></div>
      <textarea ref={editorRef} className="message-editor" value={message} onChange={(event) => setMessage(event.target.value)} rows={6} placeholder="Your ready-to-use message will appear here." />
      {shortened && limit && <p className="sms-shortened-note" role="status">This message was shortened to fit the 160-character SMS limit. Review the ending before using it.</p>}
    </div>
  );
}

export function ComplianceRules() {
  const [rules, setRules] = useState([]);
  const [editingRule, setEditingRule] = useState(null);
  const [form, setForm] = useState({
    name: "",
    rule_type: "banned_word",
    value: "",
    channel: "",
    is_active: true,
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const isAdmin = JSON.parse(localStorage.getItem("user") || "null")?.role?.toLowerCase() === "admin";

  useEffect(() => {
    if (!isAdmin) return undefined;
    let active = true;
    api
      .get("/ai/compliance-rules")
      .then((response) => {
        if (active) setRules(Array.isArray(response.data) ? response.data : []);
      })
      .catch((requestError) => {
        if (active) setError(getError(requestError));
      });
    return () => {
      active = false;
    };
  }, [isAdmin]);

  async function saveRule(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const payload = {
        ...form,
        channel: form.channel || null,
      };
      const response = editingRule
        ? await api.put(`/ai/compliance-rules/${editingRule}`, payload)
        : await api.post("/ai/compliance-rules", payload);
      setRules((items) =>
        editingRule
          ? items.map((item) => item.id === editingRule ? response.data : item)
          : [response.data, ...items],
      );
      setEditingRule(null);
      setForm({ name: "", rule_type: "banned_word", value: "", channel: "", is_active: true });
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setLoading(false);
    }
  }

  async function removeRule(ruleId) {
    try {
      await api.delete(`/ai/compliance-rules/${ruleId}`);
      setRules((items) => items.filter((item) => item.id !== ruleId));
    } catch (requestError) {
      setError(getError(requestError));
    }
  }

  if (!isAdmin) return <main className="content-studio"><div className="studio-alert"><AlertTriangle size={18} /> Admin access is required to manage compliance rules.</div></main>;

  return (
    <main className="content-studio rules-page">
      <header className="studio-heading"><div><span className="studio-eyebrow"><ShieldCheck size={15} /> Admin</span><h1>Compliance Rules</h1><p>Rules are applied to every AI review before content can be approved.</p></div></header>
      {error && <div className="studio-alert" role="alert">{error}</div>}
      <section className="studio-main-card">
        <h2>{editingRule ? "Edit rule" : "Add a rule"}</h2>
        <form className="studio-form-grid" onSubmit={saveRule}>
          <label className="studio-field">Rule name<input required minLength={2} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label className="studio-field">Rule type<select value={form.rule_type} onChange={(event) => setForm({ ...form, rule_type: event.target.value })}><option value="banned_word">Banned word</option><option value="mandatory_phrase">Mandatory phrase</option><option value="max_length">Maximum channel length</option></select></label>
          <label className="studio-field">Value<input required value={form.value} onChange={(event) => setForm({ ...form, value: event.target.value })} placeholder={form.rule_type === "max_length" ? "160" : "Phrase or word"} /></label>
          <label className="studio-field">Channel (optional)<select value={form.channel} onChange={(event) => setForm({ ...form, channel: event.target.value })}><option value="">All channels</option><option>SMS</option><option>WhatsApp</option><option>Email</option><option>Push</option></select></label>
          <label className="studio-field rule-active"><input type="checkbox" checked={form.is_active} onChange={(event) => setForm({ ...form, is_active: event.target.checked })} /> Active rule</label>
          <button className="studio-button studio-button-primary" type="submit" disabled={loading}>{loading ? <Loader2 className="studio-spin" size={16} /> : <Check size={16} />} {editingRule ? "Save rule" : "Add rule"}</button>
          {editingRule && <button className="studio-button" type="button" onClick={() => { setEditingRule(null); setForm({ name: "", rule_type: "banned_word", value: "", channel: "", is_active: true }); }}>Cancel edit</button>}
        </form>
      </section>
      <section className="rules-list">
        {rules.map((rule) => <article key={rule.id} className="rule-row"><div><strong>{rule.name}</strong><span>{rule.rule_type.replaceAll("_", " ")} · {rule.channel || "All channels"} · {rule.value} · {rule.is_active ? "Active" : "Inactive"}</span></div><div className="rule-actions"><button className="studio-button studio-button-small" type="button" onClick={() => { setEditingRule(rule.id); setForm({ name: rule.name, rule_type: rule.rule_type, value: rule.value, channel: rule.channel || "", is_active: rule.is_active }); }}>Edit</button><button className="studio-button studio-button-danger studio-button-small" type="button" onClick={() => removeRule(rule.id)}>Delete</button></div></article>)}
        {!rules.length && <p className="history-empty">No compliance rules configured yet.</p>}
      </section>
    </main>
  );
}
