import { useSuccessor } from "../store";
import { InterviewComplete } from "./InterviewComplete";
import { InterviewPlan } from "./InterviewPlan";
import { LearnedPanel } from "./LearnedPanel";
import { VoiceInterview } from "./VoiceInterview";

export function InterviewConsole() {
  const { complete } = useSuccessor();
  if (complete) return <InterviewComplete />;

  return (
    <div className="interview-layout">
      <InterviewPlan />
      <VoiceInterview />
      <LearnedPanel />
    </div>
  );
}
