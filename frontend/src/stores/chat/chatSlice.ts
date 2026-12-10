import type { StateCreator } from "zustand";
import type { ChatStore, ChatSlice } from "./state";
import { ContextSchema } from "./config";

export type ChatSliceCreator = StateCreator<ChatStore, [], [], ChatSlice>;

export function createChatSessionSlice<
  Store extends ChatStore = ChatStore,
>(): ChatSliceCreator {
  return (set) => ({
    // Temporary course configuration for testing retrieval in the agent stream.
    config: ContextSchema.parse({
      course_collection_name: null,
      embedding_model: null,
      course_name: null,
    }),
    courseSelectionInitialized: false,
    initializeCourse: (updates) => set((state) => {
      if (state.courseSelectionInitialized) return state;
      return {
        courseSelectionInitialized: true,
        config: state.config.course_collection_name
          ? state.config
          : ConfigSchema.parse({ ...state.config, ...updates }),
      };
    }),
    assistant: { id: "agent", label: "agent", description: null },
    setModel: (model) =>
      set((state) => ({
        config: ContextSchema.parse({ ...state.config, model }),
      })),

    draftMessage: null,
    attachments: [],
    pendingPrompt: null,

    setAssistant: (ass) => set({ assistant: ass } as Partial<Store>),

    setDraftMessage: (draftMessage) => set({ draftMessage } as Partial<Store>),

    addAttachments: (files) =>
      set(
        (state) =>
          ({
            attachments: [
              ...state.attachments,
              ...files.map((file) => ({
                id: crypto.randomUUID(),
                file,
              })),
            ],
          }) as Partial<Store>,
      ),

    removeAttachment: (id) =>
      set(
        (state) =>
          ({
            attachments: state.attachments.filter((item) => item.id !== id),
          }) as Partial<Store>,
      ),

    queuePrompt: (text) =>
      set({
        pendingPrompt: {
          id: crypto.randomUUID(),
          text,
        },
      } as Partial<Store>),

    // Avoid clearing a newer prompt after an older submission finishes.
    clearPendingPrompt: (id) =>
      set((state) =>
        state.pendingPrompt?.id === id ? { pendingPrompt: null } : state,
      ),

    clearDraft: () =>
      set({
        draftMessage: null,
        attachments: [],
      }),

    startNewChat: () =>
      set({
        activeThreadId: null,
        activeThreadStatus: "idle",
        activeThreadError: null,
        draftMessage: null,
        attachments: [],
        pendingPrompt: null,
      }),
    updateConfig: (updates) =>
      set((state) => ({
        courseSelectionInitialized: state.courseSelectionInitialized || "course_collection_name" in updates,
        config: ConfigSchema.parse({ ...state.config, ...updates }),
      })),
  });
}
