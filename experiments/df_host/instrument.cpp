// FILE: experiments/df_host/instrument.cpp
#include "diagnostic.hpp"
namespace df {
static bool entered=false;
static bool valid(double v) { return v>=0 && v<=1; }
static tresult load(IBStream* s,double& v) {
    double x=0;
    int32 n=0;
    if (!s || s->read(&x,sizeof x,&n)!=kResultOk || n!=sizeof x || !valid(x))
        return kInvalidArgument;
    v=x;
    return kResultOk;
}
static tresult save(IBStream* s,double v) {
    int32 n=0;
    return s && s->write(&v,sizeof v,&n)==kResultOk && n==sizeof v ? kResultOk:kResultFalse;
}
struct Controller final : Object<IEditController,IEditController_iid> {
    double value=.5;
    bool ready=false;
    tresult initialize(FUnknown* host) override {
        if (!host || ready) return kResultFalse;
        ready=true;
        return kResultOk;
    }
    tresult terminate() override { ready=false; return kResultOk; }
    tresult setComponentState(IBStream* s) override { return load(s,value); }
    tresult getState(IBStream* s) override { return save(s,value); }
    tresult setState(IBStream* s) override { return load(s,value); }
    int32 getParameterCount() override { return 1; }
    tresult getParameterInfo(int32 i,ParameterInfo& info) override {
        if (i) return kInvalidArgument;
        info={};
        info.id=level;
        std::memcpy(info.title,u"Diagnostic level",sizeof u"Diagnostic level");
        info.defaultNormalizedValue=.5;
        info.flags=ParameterInfo::kCanAutomate;
        return kResultOk;
    }
    tresult getParamStringByValue(ParamID,ParamValue,String128) override { return kNotImplemented; }
    tresult getParamValueByString(ParamID,TChar*,ParamValue&) override { return kNotImplemented; }
    double normalizedParamToPlain(ParamID,double v) override { return v; }
    double plainParamToNormalized(ParamID,double v) override { return v; }
    double getParamNormalized(ParamID id) override { return id==level?value:0; }
    tresult setParamNormalized(ParamID id,double v) override {
        if (!ready || id!=level || !valid(v)) return kInvalidArgument;
        value=v;
        return kResultOk;
    }
    tresult setComponentHandler(IComponentHandler*) override { return kResultOk; }
    IPlugView* createView(FIDString) override { return nullptr; }
};

struct Instrument final : Object<IComponent,IComponent_iid,IAudioProcessor> {
    bool ready=false, configured=false, audio=false, events=false, active=false, running=false;
    double value=.5, phase=0, step=0;
    tresult initialize(FUnknown* host) override {
        if (ready || !host) return kResultFalse;
        ready=true;
        return kResultOk;
    }
    tresult terminate() override {
        if (!ready || active || running || audio || events) return kResultFalse;
        ready=false;
        return kResultOk;
    }
    tresult getControllerClassId(TUID id) override { std::memcpy(id,control,16); return kResultOk; }
    tresult setIoMode(IoMode m) override { return m==kOfflineProcessing?kResultOk:kResultFalse; }
    int32 getBusCount(MediaType t,BusDirection d) override {
        return (t==kAudio && d==kOutput)||(t==kEvent && d==kInput);
    }
    tresult getBusInfo(MediaType t,BusDirection d,int32 i,BusInfo& b) override {
        if (i || !getBusCount(t,d)) return kInvalidArgument;
        b={}; b.mediaType=t; b.direction=d; b.busType=kMain;
        b.channelCount=t==kAudio?2:1;
        std::memcpy(b.name,u"Diagnostic",sizeof u"Diagnostic");
        return kResultOk;
    }
    tresult getRoutingInfo(RoutingInfo&,RoutingInfo&) override { return kNotImplemented; }
    tresult activateBus(MediaType t,BusDirection d,int32 i,TBool on) override {
        if (!ready || active || i || !getBusCount(t,d)) return kResultFalse;
        (t==kAudio?audio:events)=on;
        return kResultOk;
    }
    tresult setActive(TBool on) override {
        if (running || (on && !(ready && audio && events && configured))) return kResultFalse;
        active=on;
        return kResultOk;
    }
    tresult setState(IBStream* s) override { return active?kResultFalse:load(s,value); }
    tresult getState(IBStream* s) override { return active?kResultFalse:save(s,value); }
    tresult setBusArrangements(SpeakerArrangement*,int32 n,SpeakerArrangement* out,int32 m) override {
        return !n && m==1 && out && *out==SpeakerArr::kStereo?kResultOk:kResultFalse;
    }
    tresult getBusArrangement(BusDirection d,int32 i,SpeakerArrangement& a) override {
        a=SpeakerArr::kStereo;
        return d==kOutput && !i?kResultOk:kInvalidArgument;
    }
    tresult canProcessSampleSize(int32 s) override { return s==kSample32?kResultOk:kResultFalse; }
    uint32 getLatencySamples() override { return 0; }
    uint32 getTailSamples() override { return 0; }
    tresult setupProcessing(ProcessSetup& s) override {
        configured=ready && !active && s.processMode==kOffline && s.symbolicSampleSize==kSample32
            && s.maxSamplesPerBlock==block && s.sampleRate==rate;
        return configured?kResultOk:kResultFalse;
    }
    tresult setProcessing(TBool on) override {
        if (!active || (running==bool(on))) return kResultFalse;
        running=on;
        step=0;
        return kResultOk;
    }
    tresult process(ProcessData& d) override {
        if (!running || d.numSamples!=block || d.numOutputs!=1 || d.numInputs ||
            !d.outputs || d.outputs->numChannels!=2 || d.symbolicSampleSize!=kSample32 ||
            d.processMode!=kOffline) return kInvalidArgument;
        if (auto* changes=d.inputParameterChanges) {
            auto* q=changes->getParameterData(0);
            int32 offset=-1;
            double v=0;
            if (changes->getParameterCount()!=1 || !q || q->getParameterId()!=level ||
                q->getPointCount()!=1 || q->getPoint(0,offset,v)!=kResultOk || offset || !valid(v))
                return kInvalidArgument;
            value=v;
        }
        if (auto* list=d.inputEvents) {
            Event e{};
            if (list->getEventCount()!=1 || list->getEvent(0,e)!=kResultOk ||
                e.busIndex || e.sampleOffset) return kInvalidArgument;
            if (e.type==Event::kNoteOnEvent && e.noteOn.pitch==69 && e.noteOn.velocity==1) {
                phase=0;
                step=2*std::acos(-1.)*440/rate;
            } else if (e.type==Event::kNoteOffEvent && e.noteOff.pitch==69) step=0;
            else return kInvalidArgument;
        }
        d.outputs->silenceFlags=step?0:3;
        for (int i=0;i<block;i++) {
            float x=step?value*std::sin(phase):0;
            for (int c=0;c<2;c++) d.outputs->channelBuffers32[c][i]=x;
            phase+=step;
        }
        return kResultOk;
    }
};

struct Factory final : Object<IPluginFactory,IPluginFactory_iid> {
    tresult getFactoryInfo(PFactoryInfo* out) override {
        *out=PFactoryInfo("SynthKitchen diagnostic","","",0);
        return kResultOk;
    }
    int32 countClasses() override { return 2; }
    tresult getClassInfo(int32 i,PClassInfo* out) override {
        if (i<0 || i>1) return kInvalidArgument;
        *out=PClassInfo(i?control:sine,1,i?kVstComponentControllerClass:kVstAudioEffectClass,
                        i?"DF Controller":"DF Sine");
        return kResultOk;
    }
    tresult createInstance(FIDString cid,FIDString iid,void** out) override {
        *out=nullptr;
        FUnknown* obj=nullptr;
        if (same(cid,sine)) obj=static_cast<IComponent*>(new Instrument);
        if (same(cid,control)) obj=new Controller;
        if (!obj) return kNoInterface;
        auto result=obj->queryInterface(iid,out);
        obj->release();
        return result;
    }
};
}
using namespace df;
extern "C" bool ModuleEntry(void* handle) { return entered=handle!=nullptr; }
extern "C" IPluginFactory* GetPluginFactory() { return entered?new Factory:nullptr; }
extern "C" bool ModuleExit() { entered=false; return live==0; }
