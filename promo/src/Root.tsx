import { MyComposition } from "./Composition";
import { GameplayCompositions } from "./gameplay";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <MyComposition />
      <GameplayCompositions />
    </>
  );
};
