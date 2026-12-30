using MarsTrainer.UI;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MarsSurvival.UI
{
    /// <summary>
    /// Makes the blurred picture behind frosted panels (<see cref="UiGlass"/>): the finished view is halved in size
    /// four times and brought back up three, so a very wide blur costs little. It runs only while such a panel is open.
    /// </summary>
    public sealed class MarsUiBlur : ScriptableRenderPass
    {
        private const int Steps = 4;
        private static readonly int Picture = Shader.PropertyToID("_UiGlassTex"), On = Shader.PropertyToID("_UiGlassOn");
        private static MarsUiBlur pass;
        private readonly Material material;
        private readonly RTHandle[] sizes = new RTHandle[Steps];

        private MarsUiBlur(Shader shader)
        {
            material = CoreUtils.CreateEngineMaterial(shader);
            renderPassEvent = RenderPassEvent.BeforeRenderingPostProcessing;
        }

        /// <summary>Run by MarsWorldStart each time a scene with a MarsTerrain loads.</summary>
        internal static void Begin()
        {
            Shader.SetGlobalFloat(On, 0f);
            RenderPipelineManager.beginCameraRendering -= Add;
            Shader shader = Resources.Load<Shader>("Shaders/UiBlur");
            if (shader == null || !shader.isSupported) return;
            if (pass != null) pass.Release();
            pass = new MarsUiBlur(shader);
            RenderPipelineManager.beginCameraRendering += Add;
        }

        private static void Add(ScriptableRenderContext context, Camera camera)
        {
            if (!UiGlass.Wanted) { Shader.SetGlobalFloat(On, 0f); return; }
            if (camera.cameraType != CameraType.Game || camera != Camera.main) return;
            var data = camera.GetUniversalAdditionalCameraData();
            if (data != null && data.renderType == CameraRenderType.Base) data.scriptableRenderer.EnqueuePass(pass);
        }

        public override void OnCameraSetup(CommandBuffer cmd, ref RenderingData data)
        {
            RenderTextureDescriptor d = data.cameraData.cameraTargetDescriptor;
            d.depthBufferBits = 0; d.msaaSamples = 1; d.useMipMap = false;
            for (int i = 0; i < Steps; i++)
            {
                d.width = Mathf.Max(8, d.width / 2); d.height = Mathf.Max(8, d.height / 2);
                RenderingUtils.ReAllocateIfNeeded(ref sizes[i], d, FilterMode.Bilinear, TextureWrapMode.Clamp, name: "_UiGlass" + i);
            }
        }

        public override void Execute(ScriptableRenderContext context, ref RenderingData data)
        {
            RTHandle view = data.cameraData.renderer.cameraColorTargetHandle;
            if (view == null || material == null) return;
            CommandBuffer cmd = CommandBufferPool.Get("Menu glass");
            for (int i = 0; i < Steps; i++) Blitter.BlitCameraTexture(cmd, i == 0 ? view : sizes[i - 1], sizes[i], material, 0);
            for (int i = Steps - 1; i > 0; i--) Blitter.BlitCameraTexture(cmd, sizes[i], sizes[i - 1], material, 1);
            cmd.SetGlobalTexture(Picture, sizes[0]);
            cmd.SetGlobalFloat(On, 1f);
            context.ExecuteCommandBuffer(cmd);
            CommandBufferPool.Release(cmd);
        }

        private void Release()
        {
            foreach (RTHandle h in sizes) if (h != null) h.Release();
            CoreUtils.Destroy(material);
        }
    }
}
