import { configureStore } from "@reduxjs/toolkit";
import chatReducer from "./chatSlice";
import uploadReducer from "./uploadSlice";

const store = configureStore({
  reducer: {
    chat: chatReducer,
    upload: uploadReducer,
  },
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;

export default store;