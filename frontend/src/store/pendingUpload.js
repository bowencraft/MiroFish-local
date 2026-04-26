/**
 * 临时存储待上传的文件和需求
 * 用于首页点击启动引擎后立即跳转，在Process页面再进行API调用
 */
import { reactive } from 'vue'

const state = reactive({
  files: [],
  simulationRequirement: '',
  contentProfile: 'auto',
  isPending: false
})

export function setPendingUpload(files, requirement, contentProfile = 'auto') {
  state.files = files
  state.simulationRequirement = requirement
  state.contentProfile = contentProfile || 'auto'
  state.isPending = true
}

export function getPendingUpload() {
  return {
    files: state.files,
    simulationRequirement: state.simulationRequirement,
    contentProfile: state.contentProfile,
    isPending: state.isPending
  }
}

export function clearPendingUpload() {
  state.files = []
  state.simulationRequirement = ''
  state.contentProfile = 'auto'
  state.isPending = false
}

export default state
